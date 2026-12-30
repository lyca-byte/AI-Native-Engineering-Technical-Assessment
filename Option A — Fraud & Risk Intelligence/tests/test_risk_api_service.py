
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models import CustomerProfile, CustomerFeature
from app.api.risk_api_service import RiskAPIService


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def sample_customer(db_session):
    """Insert a customer with a feature snapshot."""

    now = datetime(2026, 10, 31, 17, 0, tzinfo=timezone.utc)

    customer = CustomerProfile(
        customer_id="TEST0001",
        full_name="Test Customer",
        email="test@example.com",
        phone_number="080000000001",
        registration_date=datetime(
            2026, 1, 1, tzinfo=timezone.utc
        ),
        account_status="Active",
        legacy_blocked=False,
    )

    snapshot = CustomerFeature(
        customer_id="TEST0001",
        as_of=now,
        feature_pipeline_version="feature_pipeline_v1.0",
        features={
            "transaction_count_7d": 2,
            "transaction_count_30d": 5,
        },
        feature_status={
            "transaction_count_7d": "complete",
            "transaction_count_30d": "complete",
        },
        created_at=now,
        updated_at=now,
    )

    db_session.add_all([customer, snapshot])
    db_session.commit()

    return customer


def test_get_customer_risk_customer_not_found(db_session):
    """Unknown customer should return None."""

    result = RiskAPIService.get_customer_risk(
        db=db_session,
        customer_id="UNKNOWN999",
    )

    assert result is None


def test_get_customer_risk_insufficient_data(
    db_session,
    sample_customer,
):
    """Customer without a feature snapshot should return insufficient_data."""

    # Remove the snapshot while retaining the customer.
    db_session.query(CustomerFeature).delete()
    db_session.commit()

    result = RiskAPIService.get_customer_risk(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result is not None
    assert result["customer_id"] == "TEST0001"
    assert result["as_of"] is None
    assert result["rule_based"] is None
    assert result["isolation_forest"] is None
    assert result["status"] == "insufficient_data"


@patch(
    "app.api.risk_api_service.AnomalyBasedBatchService.evaluate_batch"
)
@patch(
    "app.api.risk_api_service.RuleBasedBatchService.evaluate_batch"
)
def test_get_customer_risk_completed(
    mock_rule_batch,
    mock_anomaly_batch,
    db_session,
    sample_customer,
):
    """Both methods should return a completed risk assessment."""

    mock_rule_batch.return_value = {
        "results": [
            {
                "customer_id": "TEST0001",
                "risk_score": 40,
                "risk_category": "Medium",
                "triggered_rules": ["TRANSACTION_SPIKE"],
                "reason_codes": ["TRANSACTION_SPIKE"],
                "insufficient_evidence_rules": [],
                "evidence": {
                    "TRANSACTION_SPIKE": {
                        "actual": 6,
                        "threshold": 5,
                    }
                },
                "method_version": "rules_v1.0",
                "is_probability": False,
            }
        ],
        "metadata": {
            "evaluation_status": "completed",
        },
    }

    mock_anomaly_batch.return_value = {
        "ranking": __import__("pandas").DataFrame(
            [
                {
                    "customer_id": "TEST0001",
                    "anomaly_score": 0.15,
                    "anomaly_rank": 10,
                    "is_anomaly": True,
                    "model_version": "iforest_v1.0",
                }
            ]
        ),
        "metadata": {
            "batch_status": "completed",
            "same_training_and_evaluation_cohort": True,
            "training_as_of": "2026-10-31T17:00:00+00:00",
        },
    }

    result = RiskAPIService.get_customer_risk(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result["status"] == "completed"

    assert result["rule_based"]["risk_score"] == 40
    assert result["rule_based"]["risk_category"] == "Medium"
    assert result["rule_based"]["method_version"] == "rules_v1.0"

    assert result["isolation_forest"]["anomaly_score"] == 0.15
    assert result["isolation_forest"]["anomaly_rank"] == 10
    assert result["isolation_forest"]["is_anomaly"] is True
    assert result["isolation_forest"]["model_version"] == "iforest_v1.0"

    assert result["metadata"]["rule_based_status"] == "completed"
    assert result["metadata"]["anomaly_status"] == "completed"

    mock_rule_batch.assert_called_once()
    mock_anomaly_batch.assert_called_once()


@patch(
    "app.api.risk_api_service.AnomalyBasedBatchService.evaluate_batch"
)
@patch(
    "app.api.risk_api_service.RuleBasedBatchService.evaluate_batch"
)
def test_get_customer_risk_incomplete(
    mock_rule_batch,
    mock_anomaly_batch,
    db_session,
    sample_customer,
):
    """Missing anomaly result should return incomplete status."""

    mock_rule_batch.return_value = {
        "results": [
            {
                "customer_id": "TEST0001",
                "risk_score": 20,
                "risk_category": "Low",
                "triggered_rules": [],
                "reason_codes": [],
                "insufficient_evidence_rules": [],
                "evidence": {},
                "method_version": "rules_v1.0",
                "is_probability": False,
            }
        ],
        "metadata": {
            "evaluation_status": "completed",
        },
    }

    mock_anomaly_batch.return_value = {
        "ranking": __import__("pandas").DataFrame(
            columns=[
                "customer_id",
                "anomaly_score",
                "anomaly_rank",
                "is_anomaly",
                "model_version",
            ]
        ),
        "metadata": {
            "batch_status": "completed",
            "same_training_and_evaluation_cohort": True,
            "training_as_of": "2026-10-31T17:00:00+00:00",
        },
    }

    result = RiskAPIService.get_customer_risk(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result["status"] == "incomplete"
    assert result["rule_based"]["risk_score"] == 20
    assert result["isolation_forest"] is None

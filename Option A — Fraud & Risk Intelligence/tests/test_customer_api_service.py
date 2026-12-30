
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models import CustomerProfile, InvestigationReview
from app.api.customer_api_service import CustomerAPIService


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
def sample_customers(db_session):
    """Insert sample customers for API service tests."""

    customers = [
        CustomerProfile(
            customer_id="TEST0003",
            full_name="Customer Three",
            email="customer3@example.com",
            phone_number="080000000003",
            registration_date=datetime(
                2026, 1, 3, tzinfo=timezone.utc
            ),
            account_status="Active",
            legacy_blocked=False,
        ),
        CustomerProfile(
            customer_id="TEST0001",
            full_name="Customer One",
            email="customer1@example.com",
            phone_number="080000000001",
            registration_date=datetime(
                2026, 1, 1, tzinfo=timezone.utc
            ),
            account_status="Active",
            legacy_blocked=False,
        ),
        CustomerProfile(
            customer_id="TEST0002",
            full_name="Customer Two",
            email="customer2@example.com",
            phone_number="080000000002",
            registration_date=datetime(
                2026, 1, 2, tzinfo=timezone.utc
            ),
            account_status="Inactive",
            legacy_blocked=False,
        ),
    ]

    db_session.add_all(customers)
    db_session.commit()

    return customers


def test_list_customers_success(db_session, sample_customers):
    """Customers should be returned in deterministic order."""

    result = CustomerAPIService.list_customers(db_session)

    assert result.total == 3
    assert len(result.customers) == 3

    customer_ids = [
        customer.customer_id
        for customer in result.customers
    ]

    assert customer_ids == [
        "TEST0001",
        "TEST0002",
        "TEST0003",
    ]


def test_list_customers_pagination(db_session, sample_customers):
    """Pagination should return the requested subset."""

    result = CustomerAPIService.list_customers(
        db=db_session,
        skip=1,
        limit=1,
    )

    assert result.total == 3
    assert len(result.customers) == 1
    assert result.customers[0].customer_id == "TEST0002"


def test_list_customers_invalid_pagination(db_session):
    """Invalid pagination parameters should raise ValueError."""

    with pytest.raises(ValueError, match="skip cannot be negative"):
        CustomerAPIService.list_customers(
            db=db_session,
            skip=-1,
            limit=10,
        )

    with pytest.raises(
        ValueError,
        match="limit must be greater than zero",
    ):
        CustomerAPIService.list_customers(
            db=db_session,
            skip=0,
            limit=0,
        )


def test_get_customer_detail_success(
    db_session,
    sample_customers,
):
    """Customer detail without a feature snapshot is insufficient."""

    result = CustomerAPIService.get_customer_detail(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result is not None
    assert result.profile.customer_id == "TEST0001"
    assert result.profile.full_name == "Customer One"

    assert result.login_events == []
    assert result.transactions == []
    assert result.devices == []
    assert result.investigation_reviews == []

    assert result.rule_based_risk is None
    assert result.anomaly_risk is None

    assert result.risk_assessment_status == "insufficient_data"
    assert result.risk_assessment_message is not None
    assert result.risk_as_of is None
    assert result.feature_pipeline_version is None


def test_get_customer_detail_completed_risk_assessment(
    db_session,
    sample_customers,
):
    """Customer detail should include both completed risk methods."""

    as_of = datetime(
        2026, 10, 31, 17, 0, tzinfo=timezone.utc
    )

    risk_result = {
        "customer_id": "TEST0001",
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "rule_based": {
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
            "as_of": as_of,
            "is_probability": False,
        },
        "isolation_forest": {
            "customer_id": "TEST0001",
            "anomaly_score": 0.15,
            "anomaly_rank": 10,
            "is_anomaly": True,
            "model_version": "iforest_v1.0",
            "as_of": as_of,
            "is_probability": False,
        },
        "metadata": {},
        "status": "completed",
        "message": None,
    }

    with patch(
        "app.api.customer_api_service.RiskAPIService.get_customer_risk",
        return_value=risk_result,
    ) as mock_risk:
        result = CustomerAPIService.get_customer_detail(
            db=db_session,
            customer_id="TEST0001",
        )

    mock_risk.assert_called_once_with(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result is not None
    assert result.risk_assessment_status == "completed"
    assert result.risk_assessment_message is None
    assert result.risk_as_of == as_of
    assert (
        result.feature_pipeline_version
        == "feature_pipeline_v1.0"
    )

    assert result.rule_based_risk is not None
    assert result.rule_based_risk.customer_id == "TEST0001"
    assert result.rule_based_risk.risk_score == 40
    assert result.rule_based_risk.risk_category == "Medium"
    assert result.rule_based_risk.method_version == "rules_v1.0"

    assert result.anomaly_risk is not None
    assert result.anomaly_risk.customer_id == "TEST0001"
    assert result.anomaly_risk.anomaly_score == 0.15
    assert result.anomaly_risk.anomaly_rank == 10
    assert result.anomaly_risk.is_anomaly is True
    assert result.anomaly_risk.model_version == "iforest_v1.0"


def test_get_customer_detail_incomplete_risk_assessment(
    db_session,
    sample_customers,
):
    """Available method results should remain visible when incomplete."""

    as_of = datetime(
        2026, 10, 31, 17, 0, tzinfo=timezone.utc
    )

    risk_result = {
        "customer_id": "TEST0001",
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "rule_based": {
            "customer_id": "TEST0001",
            "risk_score": 20,
            "risk_category": "Low",
            "triggered_rules": [],
            "reason_codes": [],
            "insufficient_evidence_rules": [],
            "evidence": {},
            "method_version": "rules_v1.0",
            "as_of": as_of,
            "is_probability": False,
        },
        "isolation_forest": None,
        "metadata": {},
        "status": "incomplete",
        "message": (
            "One or more risk assessment methods did not "
            "produce a result for this customer."
        ),
    }

    with patch(
        "app.api.customer_api_service.RiskAPIService.get_customer_risk",
        return_value=risk_result,
    ):
        result = CustomerAPIService.get_customer_detail(
            db=db_session,
            customer_id="TEST0001",
        )

    assert result is not None
    assert result.risk_assessment_status == "incomplete"
    assert result.risk_assessment_message is not None

    assert result.rule_based_risk is not None
    assert result.rule_based_risk.risk_score == 20

    assert result.anomaly_risk is None


def test_get_customer_detail_investigation_history(
    db_session,
    sample_customers,
):
    """Customer detail should include reviews newest first."""

    db_session.add_all(
        [
            InvestigationReview(
                customer_id="TEST0001",
                outcome="inconclusive",
                analyst_note="Initial investigation.",
                review_timestamp=datetime(
                    2026, 12, 1, tzinfo=timezone.utc
                ),
            ),
            InvestigationReview(
                customer_id="TEST0001",
                outcome="confirmed_fraud",
                analyst_note="Additional evidence found.",
                review_timestamp=datetime(
                    2026, 12, 2, tzinfo=timezone.utc
                ),
            ),
        ]
    )
    db_session.commit()

    result = CustomerAPIService.get_customer_detail(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result is not None
    assert len(result.investigation_reviews) == 2

    latest_review = result.investigation_reviews[0]
    earlier_review = result.investigation_reviews[1]

    assert latest_review.outcome == "confirmed_fraud"
    assert latest_review.analyst_note == "Additional evidence found."

    assert earlier_review.outcome == "inconclusive"
    assert earlier_review.analyst_note == "Initial investigation."

    for review in result.investigation_reviews:
        assert review.review_timestamp.tzinfo is not None
        assert review.review_timestamp.utcoffset().total_seconds() == 0


def test_get_customer_detail_customer_not_found(db_session):
    """Unknown customers should return None without risk evaluation."""

    with patch(
        "app.api.customer_api_service.RiskAPIService.get_customer_risk"
    ) as mock_risk:
        result = CustomerAPIService.get_customer_detail(
            db=db_session,
            customer_id="UNKNOWN999",
        )

    assert result is None
    mock_risk.assert_not_called()

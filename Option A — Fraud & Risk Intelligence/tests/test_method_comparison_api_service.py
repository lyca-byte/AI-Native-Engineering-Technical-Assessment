
from datetime import datetime, timezone
from unittest.mock import patch

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.method_comparison_api_service import (
    MethodComparisonAPIService,
)
from app.database.base import Base
from app.models import CustomerFeature, CustomerProfile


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
def sample_feature_snapshot(db_session):
    """Insert a customer and its feature snapshot."""

    as_of = datetime(
        2026, 10, 31, 17, 0, tzinfo=timezone.utc
    )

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
        as_of=as_of,
        feature_pipeline_version="feature_pipeline_v1.0",
        features={
            "transaction_count_7d": 2,
            "transaction_count_30d": 5,
        },
        feature_status={
            "transaction_count_7d": "complete",
            "transaction_count_30d": "complete",
        },
        created_at=as_of,
        updated_at=as_of,
    )

    db_session.add_all([customer, snapshot])
    db_session.commit()

    return snapshot


def test_compare_methods_without_feature_snapshot(db_session):
    """No snapshot should return insufficient_data."""

    with (
        patch(
            "app.api.method_comparison_api_service."
            "RuleBasedBatchService.evaluate_batch"
        ) as mock_rule,
        patch(
            "app.api.method_comparison_api_service."
            "AnomalyBasedBatchService.evaluate_batch"
        ) as mock_anomaly,
        patch(
            "app.api.method_comparison_api_service."
            "MethodComparisonService.compare"
        ) as mock_comparison,
    ):
        result = MethodComparisonAPIService.compare_methods(
            db=db_session
        )

    assert result == {
        "metadata": {
            "comparison_status": "insufficient_data",
            "total_customers_compared": 0,
        },
        "comparison": [],
    }

    mock_rule.assert_not_called()
    mock_anomaly.assert_not_called()
    mock_comparison.assert_not_called()


def test_compare_methods_completed(
    db_session,
    sample_feature_snapshot,
):
    """Both methods should be evaluated and their results compared."""

    comparison_dataframe = pd.DataFrame(
        [
            {
                "customer_id": "TEST0001",
                "risk_score": 40,
                "anomaly_score": 0.15,
                "anomaly_rank": 1,
            }
        ]
    )

    comparison_metadata = {
        "evaluation_as_of": "2026-10-31T17:00:00+00:00",
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "rule_method_version": "rules_v1.0",
        "anomaly_model_version": "iforest_v1.0",
        "total_customers_compared": 1,
        "top_n": 20,
        "effective_top_n": 1,
        "overlap_count": 1,
        "rule_only_count": 0,
        "anomaly_only_count": 0,
        "jaccard_similarity": 1.0,
        "comparison_status": "completed",
    }

    rule_batch_result = {
        "results": [],
        "metadata": {"evaluation_status": "completed"},
    }

    anomaly_batch_result = {
        "ranking": pd.DataFrame(),
        "metadata": {"batch_status": "completed"},
    }

    with (
        patch(
            "app.api.method_comparison_api_service."
            "RuleBasedBatchService.evaluate_batch",
            return_value=rule_batch_result,
        ) as mock_rule,
        patch(
            "app.api.method_comparison_api_service."
            "AnomalyBasedBatchService.evaluate_batch",
            return_value=anomaly_batch_result,
        ) as mock_anomaly,
        patch(
            "app.api.method_comparison_api_service."
            "MethodComparisonService.compare",
            return_value={
                "metadata": comparison_metadata,
                "comparison": comparison_dataframe,
            },
        ) as mock_comparison,
    ):
        result = MethodComparisonAPIService.compare_methods(
            db=db_session,
            top_n=20,
        )

    assert result["metadata"] == comparison_metadata
    assert result["comparison"] == [
        {
            "customer_id": "TEST0001",
            "risk_score": 40,
            "anomaly_score": 0.15,
            "anomaly_rank": 1,
        }
    ]

    mock_rule.assert_called_once()
    mock_anomaly.assert_called_once()
    mock_comparison.assert_called_once()

    # Both batch services must use the latest snapshot's as_of
    # and feature pipeline version.
    rule_kwargs = mock_rule.call_args.kwargs
    anomaly_kwargs = mock_anomaly.call_args.kwargs

    assert rule_kwargs["feature_pipeline_version"] == (
        "feature_pipeline_v1.0"
    )
    assert anomaly_kwargs["feature_pipeline_version"] == (
        "feature_pipeline_v1.0"
    )

    assert rule_kwargs["as_of"] == anomaly_kwargs["as_of"]
    assert rule_kwargs["as_of"].tzinfo == timezone.utc

    # The comparison service must receive the requested top_n.
    assert mock_comparison.call_args.kwargs["top_n"] == 20


@pytest.mark.parametrize(
    "invalid_top_n",
    [
        0,
        -1,
        1.5,
        "20",
        True,
        None,
    ],
)
def test_compare_methods_invalid_top_n(
    db_session,
    invalid_top_n,
):
    """Invalid top_n values should raise ValueError."""

    with pytest.raises(
        ValueError,
        match="top_n must be a positive integer",
    ):
        MethodComparisonAPIService.compare_methods(
            db=db_session,
            top_n=invalid_top_n,
        )


def test_dataframe_to_records_empty_dataframe():
    """An empty DataFrame should become an empty list."""

    result = MethodComparisonAPIService.dataframe_to_records(
        pd.DataFrame()
    )

    assert result == []


def test_dataframe_to_records_handles_missing_values():
    """Missing DataFrame values should become JSON-compatible nulls."""

    dataframe = pd.DataFrame(
        [
            {
                "customer_id": "TEST0001",
                "risk_score": 40,
                "anomaly_score": float("nan"),
            }
        ]
    )

    result = MethodComparisonAPIService.dataframe_to_records(
        dataframe
    )

    assert result == [
        {
            "customer_id": "TEST0001",
            "risk_score": 40,
            "anomaly_score": None,
        }
    ]

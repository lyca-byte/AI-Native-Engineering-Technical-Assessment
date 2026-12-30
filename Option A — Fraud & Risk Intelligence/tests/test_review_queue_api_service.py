
from datetime import datetime, timezone
from unittest.mock import patch

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models import (
    CustomerFeature,
    CustomerProfile,
    InvestigationReview,
)
from app.api.review_queue_api_service import ReviewQueueAPIService


AS_OF = datetime(
    2026, 10, 31, 17, 0, tzinfo=timezone.utc
)

FEATURE_VERSION = "feature_pipeline_v1.0"


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    db = testing_session()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def sample_customers(db_session):
    """Insert three customers and one shared feature snapshot."""

    customers = [
        CustomerProfile(
            customer_id="TEST0001",
            full_name="Customer One",
            email="one@example.com",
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
            email="two@example.com",
            phone_number="080000000002",
            registration_date=datetime(
                2026, 1, 2, tzinfo=timezone.utc
            ),
            account_status="Active",
            legacy_blocked=False,
        ),
        CustomerProfile(
            customer_id="TEST0003",
            full_name="Customer Three",
            email="three@example.com",
            phone_number="080000000003",
            registration_date=datetime(
                2026, 1, 3, tzinfo=timezone.utc
            ),
            account_status="Active",
            legacy_blocked=False,
        ),
    ]

    snapshots = [
        CustomerFeature(
            customer_id=customer.customer_id,
            as_of=AS_OF,
            feature_pipeline_version=FEATURE_VERSION,
            features={
                "transaction_count_7d": 2,
                "transaction_count_30d": 5,
            },
            feature_status={
                "transaction_count_7d": "complete",
                "transaction_count_30d": "complete",
            },
            created_at=AS_OF,
            updated_at=AS_OF,
        )
        for customer in customers
    ]

    db_session.add_all(customers + snapshots)
    db_session.commit()

    return customers


def make_rule_result(
    customer_id,
    risk_score,
    risk_category,
):
    """Build a representative Rule-Based result."""

    return {
        "customer_id": customer_id,
        "risk_score": risk_score,
        "risk_category": risk_category,
        "triggered_rules": ["TRANSACTION_SPIKE"],
        "reason_codes": ["TRANSACTION_SPIKE"],
        "insufficient_evidence_rules": [],
        "evidence": {
            "TRANSACTION_SPIKE": {
                "actual": 6,
                "threshold": 5,
                "window": "7d",
            }
        },
        "method_version": "rules_v1.0",
        "is_probability": False,
    }


def make_rule_batch_result(results):
    """Build a representative Rule-Based batch response."""

    return {
        "results": results,
        "metadata": {
            "feature_pipeline_version": FEATURE_VERSION,
            "method_version": "rules_v1.0",
            "as_of": AS_OF.isoformat(),
            "processed_records": len(results),
            "rules_per_customer": 5,
            "total_rule_evaluations": len(results) * 5,
            "evaluation_status": "completed",
        },
    }


def make_anomaly_batch_result(ranking, excluded=None):
    """Build a representative Isolation Forest batch response."""

    if excluded is None:
        excluded = []

    return {
        "ranking": ranking,
        "scores": ranking.copy(),
        "excluded": excluded,
        "metadata": {
            "model_version": "iforest_v1.0",
            "evaluation_as_of": AS_OF.isoformat(),
            "training_as_of": AS_OF.isoformat(),
            "batch_status": "completed",
            "records_read": len(ranking) + len(excluded),
            "scored_records": len(ranking),
            "excluded_records": len(excluded),
            "same_training_and_evaluation_cohort": True,
        },
        "dataset_summary": {},
    }


def make_anomaly_ranking(records):
    """Build an Isolation Forest ranking DataFrame."""

    return pd.DataFrame(
        records,
        columns=[
            "customer_id",
            "anomaly_score",
            "anomaly_rank",
            "is_anomaly",
        ],
    )


def make_excluded_record(
    customer_id,
    insufficient_features=None,
):
    """Build a representative excluded customer record."""

    if insufficient_features is None:
        insufficient_features = [
            "transaction_count_7d"
        ]

    return {
        "customer_id": customer_id,
        "exclusion_reason": "insufficient_history",
        "insufficient_features": insufficient_features,
    }


def test_get_review_queue_rule_based(
    db_session,
    sample_customers,
):
    """Rule-Based queue should use score priority and deterministic ties."""

    batch_result = make_rule_batch_result([
        make_rule_result("TEST0003", 40, "Medium"),
        make_rule_result("TEST0002", 60, "High"),
        make_rule_result("TEST0001", 60, "High"),
    ])

    with patch(
        "app.api.review_queue_api_service."
        "RuleBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ) as mock_rule, patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
    ) as mock_anomaly:

        result = ReviewQueueAPIService.get_review_queue(
            db=db_session,
            selected_method="rule_based",
        )

    assert result.selected_method == "rule_based"
    assert result.total == 3
    assert result.method_version == "rules_v1.0"
    assert result.as_of == AS_OF

    assert [
        item.customer_id for item in result.customers
    ] == [
        "TEST0001",
        "TEST0002",
        "TEST0003",
    ]

    assert [
        item.priority_rank for item in result.customers
    ] == [1, 2, 3]

    first_item = result.customers[0]

    assert first_item.customer_name == "Customer One"
    assert first_item.risk_score == 60
    assert first_item.risk_category == "High"
    assert first_item.reason_codes == ["TRANSACTION_SPIKE"]
    assert first_item.evidence["TRANSACTION_SPIKE"]["actual"] == 6
    assert first_item.anomaly_score is None
    assert first_item.anomaly_rank is None
    assert first_item.investigation_status == "pending"

    mock_rule.assert_called_once()
    mock_anomaly.assert_not_called()


def test_get_review_queue_rule_based_uses_latest_review(
    db_session,
    sample_customers,
):
    """Queue status should reflect the latest investigation review."""

    customer = sample_customers[0]

    older_review = InvestigationReview(
        review_id="review-older",
        customer_id=customer.customer_id,
        outcome="confirmed_legitimate",
        analyst_note="Earlier review",
        review_timestamp=datetime(
            2026, 11, 1, 10, 0, tzinfo=timezone.utc
        ),
    )

    newer_review = InvestigationReview(
        review_id="review-newer",
        customer_id=customer.customer_id,
        outcome="confirmed_fraud",
        analyst_note="Latest review",
        review_timestamp=datetime(
            2026, 11, 2, 10, 0, tzinfo=timezone.utc
        ),
    )

    db_session.add_all([older_review, newer_review])
    db_session.commit()

    batch_result = make_rule_batch_result([
        make_rule_result("TEST0001", 40, "Medium"),
    ])

    with patch(
        "app.api.review_queue_api_service."
        "RuleBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        result = ReviewQueueAPIService.get_review_queue(
            db=db_session,
            selected_method="rule_based",
        )

    assert result.customers[0].investigation_status == "confirmed_fraud"


def test_get_review_queue_isolation_forest(
    db_session,
    sample_customers,
):
    """Isolation Forest queue should preserve anomaly ranking."""

    ranking = make_anomaly_ranking([
        {
            "customer_id": "TEST0002",
            "anomaly_score": 0.25,
            "anomaly_rank": 1,
            "is_anomaly": True,
        },
        {
            "customer_id": "TEST0001",
            "anomaly_score": 0.10,
            "anomaly_rank": 2,
            "is_anomaly": False,
        },
        {
            "customer_id": "TEST0003",
            "anomaly_score": -0.02,
            "anomaly_rank": 3,
            "is_anomaly": False,
        },
    ])

    batch_result = make_anomaly_batch_result(ranking)

    with patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ) as mock_anomaly, patch(
        "app.api.review_queue_api_service."
        "RuleBasedBatchService.evaluate_batch",
    ) as mock_rule:

        result = ReviewQueueAPIService.get_review_queue(
            db=db_session,
            selected_method="isolation_forest",
        )

    assert result.selected_method == "isolation_forest"
    assert result.total == 3
    assert result.method_version == "iforest_v1.0"
    assert result.excluded_total == 0
    assert result.excluded_customers == []

    assert [
        item.customer_id for item in result.customers
    ] == [
        "TEST0002",
        "TEST0001",
        "TEST0003",
    ]

    assert [
        item.priority_rank for item in result.customers
    ] == [1, 2, 3]

    first_item = result.customers[0]

    assert first_item.customer_name == "Customer Two"
    assert first_item.anomaly_score == 0.25
    assert first_item.anomaly_rank == 1
    assert first_item.is_anomaly is True

    assert first_item.reason_codes == []
    assert first_item.evidence == {}

    assert first_item.risk_score is None
    assert first_item.risk_category is None

    assert first_item.investigation_status == "pending"

    mock_anomaly.assert_called_once()
    mock_rule.assert_not_called()


def test_get_review_queue_invalid_method(db_session):
    """Unsupported methods should be rejected."""

    with pytest.raises(
        ValueError,
        match="Unsupported review queue method",
    ):
        ReviewQueueAPIService.get_review_queue(
            db=db_session,
            selected_method="unsupported",
        )


def test_get_review_queue_without_feature_snapshot(db_session):
    """Queue generation should fail when no feature snapshot exists."""

    with pytest.raises(
        ValueError,
        match="No feature snapshots",
    ):
        ReviewQueueAPIService.get_review_queue(
            db=db_session,
            selected_method="rule_based",
        )


def test_get_review_queue_missing_customer_profile(
    db_session,
    sample_customers,
):
    """Missing customer profiles should not be silently ignored."""

    batch_result = make_rule_batch_result([
        make_rule_result("UNKNOWN999", 50, "Medium"),
    ])

    with patch(
        "app.api.review_queue_api_service."
        "RuleBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        with pytest.raises(
            ValueError,
            match="without matching customer profiles",
        ):
            ReviewQueueAPIService.get_review_queue(
                db=db_session,
                selected_method="rule_based",
            )


def test_get_review_queue_rejects_mismatched_as_of(
    db_session,
    sample_customers,
):
    """Batch output must use the selected feature snapshot timestamp."""

    batch_result = make_rule_batch_result([
        make_rule_result("TEST0001", 40, "Medium"),
    ])

    batch_result["metadata"]["as_of"] = (
        "2026-10-30T17:00:00+00:00"
    )

    with patch(
        "app.api.review_queue_api_service."
        "RuleBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        with pytest.raises(
            ValueError,
            match="timestamp does not match",
        ):
            ReviewQueueAPIService.get_review_queue(
                db=db_session,
                selected_method="rule_based",
            )


def test_get_review_queue_rejects_incomplete_anomaly_batch(
    db_session,
    sample_customers,
):
    """Incomplete anomaly batch must not produce a successful queue."""

    ranking = make_anomaly_ranking([
        {
            "customer_id": "TEST0001",
            "anomaly_score": 0.15,
            "anomaly_rank": 1,
            "is_anomaly": True,
        }
    ])

    batch_result = make_anomaly_batch_result(ranking)
    batch_result["metadata"]["batch_status"] = "failed"

    with patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        with pytest.raises(
            ValueError,
            match="evaluation was not completed",
        ):
            ReviewQueueAPIService.get_review_queue(
                db=db_session,
                selected_method="isolation_forest",
            )


def test_get_review_queue_isolation_forest_with_excluded_customers(
    db_session,
    sample_customers,
):
    """Eligible and excluded customers should both be represented."""

    ranking = make_anomaly_ranking([
        {
            "customer_id": "TEST0002",
            "anomaly_score": 0.25,
            "anomaly_rank": 1,
            "is_anomaly": True,
        },
        {
            "customer_id": "TEST0001",
            "anomaly_score": 0.10,
            "anomaly_rank": 2,
            "is_anomaly": False,
        },
    ])

    excluded = [
        make_excluded_record(
            "TEST0003",
            ["transaction_count_7d", "failed_login_count_7d"],
        )
    ]

    batch_result = make_anomaly_batch_result(
        ranking,
        excluded,
    )

    with patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        result = ReviewQueueAPIService.get_review_queue(
            db=db_session,
            selected_method="isolation_forest",
        )

    assert result.total == 2
    assert result.excluded_total == 1

    assert [
        item.customer_id for item in result.customers
    ] == ["TEST0002", "TEST0001"]

    excluded_customer = result.excluded_customers[0]

    assert excluded_customer.customer_id == "TEST0003"
    assert excluded_customer.exclusion_reason == "insufficient_history"
    assert excluded_customer.insufficient_features == [
        "transaction_count_7d",
        "failed_login_count_7d",
    ]

    assert not any(
        item.customer_id == excluded_customer.customer_id
        for item in result.customers
    )


def test_get_review_queue_all_anomaly_customers_excluded(
    db_session,
    sample_customers,
):
    """An empty ranking is valid when all customers are excluded."""

    ranking = make_anomaly_ranking([])

    excluded = [
        make_excluded_record("TEST0001"),
        make_excluded_record(
            "TEST0002",
            ["failed_login_count_7d"],
        ),
        make_excluded_record(
            "TEST0003",
            ["distinct_devices_30d"],
        ),
    ]

    batch_result = make_anomaly_batch_result(
        ranking,
        excluded,
    )

    with patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        result = ReviewQueueAPIService.get_review_queue(
            db=db_session,
            selected_method="isolation_forest",
        )

    assert result.selected_method == "isolation_forest"
    assert result.total == 0
    assert result.customers == []

    assert result.excluded_total == 3

    assert [
        customer.customer_id
        for customer in result.excluded_customers
    ] == [
        "TEST0001",
        "TEST0002",
        "TEST0003",
    ]


def test_get_review_queue_rejects_customer_in_both_ranking_and_excluded(
    db_session,
    sample_customers,
):
    """A customer cannot be eligible and excluded simultaneously."""

    ranking = make_anomaly_ranking([
        {
            "customer_id": "TEST0001",
            "anomaly_score": 0.15,
            "anomaly_rank": 1,
            "is_anomaly": True,
        }
    ])

    excluded = [
        make_excluded_record("TEST0001"),
    ]

    batch_result = make_anomaly_batch_result(
        ranking,
        excluded,
    )

    with patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        with pytest.raises(
            ValueError,
            match="both eligible and excluded",
        ):
            ReviewQueueAPIService.get_review_queue(
                db=db_session,
                selected_method="isolation_forest",
            )


def test_get_review_queue_rejects_inconsistent_anomaly_batch_counts(
    db_session,
    sample_customers,
):
    """Batch metadata counts must match ranking and excluded records."""

    ranking = make_anomaly_ranking([
        {
            "customer_id": "TEST0001",
            "anomaly_score": 0.15,
            "anomaly_rank": 1,
            "is_anomaly": True,
        }
    ])

    batch_result = make_anomaly_batch_result(ranking)

    batch_result["metadata"]["records_read"] = 3

    with patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        with pytest.raises(
            ValueError,
            match="does not match its records",
        ):
            ReviewQueueAPIService.get_review_queue(
                db=db_session,
                selected_method="isolation_forest",
            )


def test_get_review_queue_rejects_invalid_excluded_record(
    db_session,
    sample_customers,
):
    """Excluded records without a valid reason must be rejected."""

    ranking = make_anomaly_ranking([
        {
            "customer_id": "TEST0001",
            "anomaly_score": 0.15,
            "anomaly_rank": 1,
            "is_anomaly": True,
        }
    ])

    invalid_excluded = [
        {
            "customer_id": "TEST0002",
            "insufficient_features": [
                "transaction_count_7d"
            ],
        }
    ]

    batch_result = make_anomaly_batch_result(
        ranking,
        invalid_excluded,
    )

    with patch(
        "app.api.review_queue_api_service."
        "AnomalyBasedBatchService.evaluate_batch",
        return_value=batch_result,
    ):
        with pytest.raises(
            ValueError,
            match="Exclusion reason is missing",
        ):
            ReviewQueueAPIService.get_review_queue(
                db=db_session,
                selected_method="isolation_forest",
            )

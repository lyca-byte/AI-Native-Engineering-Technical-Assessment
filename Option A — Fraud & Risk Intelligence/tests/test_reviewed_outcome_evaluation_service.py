
from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

from app.database.connection import SessionLocal
from app.evaluation.reviewed_outcome_evaluation_service import (
    ReviewedOutcomeEvaluationService,
)
from app.anomaly_detection.anomaly_dataset_service import (
    FEATURE_PIPELINE_VERSION,
)
from app.evaluation.rule_based_batch_service import (
    RuleBasedBatchService,
)
from app.evaluation.anomaly_based_batch_service import (
    AnomalyBasedBatchService,
)
from app.evaluation.method_comparison_service import (
    MethodComparisonService,
)


AS_OF = datetime(
    2026,
    10,
    31,
    17,
    0,
    tzinfo=timezone.utc,
)


class FakeDatabaseResult:
    """Provide a minimal SQLAlchemy-like scalars result."""

    def __init__(self, records):
        self.records = records

    def all(self):
        return self.records


class FakeDatabase:
    """Provide controlled reviewed outcomes for unit tests."""

    def __init__(self, reviews):
        self.reviews = reviews

    def scalars(self, statement):
        return FakeDatabaseResult(self.reviews)


def create_review(
    review_id="REV0001",
    customer_id="CUST0001",
    outcome="confirmed_fraud",
    review_timestamp=None,
):
    """Create a controlled reviewed outcome record."""

    if review_timestamp is None:
        review_timestamp = datetime(
            2026,
            11,
            10,
            10,
            0,
            tzinfo=timezone.utc,
        )

    return SimpleNamespace(
        review_id=review_id,
        customer_id=customer_id,
        outcome=outcome,
        review_timestamp=review_timestamp,
    )


def create_comparison_result():
    """Create a controlled method comparison result."""

    comparison = pd.DataFrame(
        [
            {
                "customer_id": "CUST0001",
                "rule_rank": 1,
                "anomaly_rank": 2,
                "risk_score": 40.0,
                "anomaly_score": 0.15,
                "is_anomaly": True,
            },
            {
                "customer_id": "CUST0002",
                "rule_rank": 2,
                "anomaly_rank": 1,
                "risk_score": 35.0,
                "anomaly_score": 0.17,
                "is_anomaly": True,
            },
            {
                "customer_id": "CUST0003",
                "rule_rank": 3,
                "anomaly_rank": 3,
                "risk_score": 20.0,
                "anomaly_score": 0.08,
                "is_anomaly": False,
            },
            {
                "customer_id": "CUST0004",
                "rule_rank": 4,
                "anomaly_rank": 4,
                "risk_score": 10.0,
                "anomaly_score": 0.03,
                "is_anomaly": False,
            },
        ]
    )

    return {
        "comparison": comparison,
        "metadata": {
            "evaluation_as_of": AS_OF.isoformat(),
            "comparison_status": "completed",
        },
    }


# ------------------------------------------------------
# 1. Load reviewed outcomes
# ------------------------------------------------------

def test_load_reviewed_outcomes_success():
    reviews = [
        create_review(
            review_id="REV0001",
            customer_id="CUST0001",
            outcome="confirmed_fraud",
        ),
        create_review(
            review_id="REV0002",
            customer_id="CUST0002",
            outcome="confirmed_legitimate",
        ),
    ]

    db = FakeDatabase(reviews)

    results = (
        ReviewedOutcomeEvaluationService.load_reviewed_outcomes(
            db=db,
            evaluation_as_of=AS_OF,
        )
    )

    assert len(results) == 2
    assert results[0]["outcome"] == "confirmed_fraud"
    assert results[1]["outcome"] == "confirmed_legitimate"


def test_load_reviewed_outcomes_rejects_duplicate_customer():
    reviews = [
        create_review(
            review_id="REV0001",
            customer_id="CUST0001",
        ),
        create_review(
            review_id="REV0002",
            customer_id="CUST0001",
        ),
    ]

    db = FakeDatabase(reviews)

    with pytest.raises(
        ValueError,
        match="Multiple reviewed outcomes",
    ):
        ReviewedOutcomeEvaluationService.load_reviewed_outcomes(
            db=db,
            evaluation_as_of=AS_OF,
        )


def test_load_reviewed_outcomes_rejects_unknown_outcome():
    reviews = [
        create_review(
            outcome="unknown_label",
        ),
    ]

    db = FakeDatabase(reviews)

    with pytest.raises(
        ValueError,
        match="Unknown review outcome",
    ):
        ReviewedOutcomeEvaluationService.load_reviewed_outcomes(
            db=db,
            evaluation_as_of=AS_OF,
        )


def test_load_reviewed_outcomes_rejects_review_before_as_of():
    reviews = [
        create_review(
            review_timestamp=datetime(
                2026,
                10,
                30,
                10,
                0,
                tzinfo=timezone.utc,
            ),
        ),
    ]

    db = FakeDatabase(reviews)

    with pytest.raises(
        ValueError,
        match="must occur after",
    ):
        ReviewedOutcomeEvaluationService.load_reviewed_outcomes(
            db=db,
            evaluation_as_of=AS_OF,
        )


# ------------------------------------------------------
# 2. Evaluate controlled comparison results
# ------------------------------------------------------

def test_evaluate_separates_reviewed_and_unreviewed_customers():
    reviews = [
        create_review(
            review_id="REV0001",
            customer_id="CUST0001",
            outcome="confirmed_fraud",
        ),
        create_review(
            review_id="REV0002",
            customer_id="CUST0002",
            outcome="confirmed_legitimate",
        ),
        create_review(
            review_id="REV0003",
            customer_id="CUST0003",
            outcome="inconclusive",
        ),
    ]

    db = FakeDatabase(reviews)

    result = ReviewedOutcomeEvaluationService.evaluate(
        db=db,
        comparison_result=create_comparison_result(),
    )

    metadata = result["metadata"]

    assert metadata["total_customers"] == 4
    assert metadata["reviewed_customers"] == 3

    assert metadata["confirmed_fraud_count"] == 1
    assert metadata["confirmed_legitimate_count"] == 1
    assert metadata["inconclusive_count"] == 1
    assert metadata["unreviewed_count"] == 1

    assert metadata["binary_labeled_count"] == 2
    assert metadata["labels_used_for_training"] is False

    assert len(result["confirmed_fraud"]) == 1
    assert len(result["confirmed_legitimate"]) == 1
    assert len(result["inconclusive"]) == 1
    assert len(result["unreviewed"]) == 1


def test_evaluate_preserves_all_customer_records():
    reviews = [
        create_review(
            customer_id="CUST0001",
            outcome="confirmed_fraud",
        ),
    ]

    db = FakeDatabase(reviews)

    result = ReviewedOutcomeEvaluationService.evaluate(
        db=db,
        comparison_result=create_comparison_result(),
    )

    assert len(result["results"]) == 4

    assert result["results"]["customer_id"].is_unique

    assert (
        len(result["confirmed_fraud"])
        + len(result["confirmed_legitimate"])
        + len(result["inconclusive"])
        + len(result["unreviewed"])
        == 4
    )


# ------------------------------------------------------
# 3. Real database integration
# ------------------------------------------------------

def test_reviewed_outcome_evaluation_with_real_data():
    db = SessionLocal()

    try:
        print("\n" + "=" * 70)
        print("RISK LENS - REVIEWED OUTCOME EVALUATION")
        print("=" * 70)

        # Step 1: Rule-Based batch evaluation.
        print("\nSTEP 1: RULE-BASED BATCH EVALUATION")

        rule_batch_result = (
            RuleBasedBatchService.evaluate_batch(
                db=db,
                as_of=AS_OF,
                feature_pipeline_version=FEATURE_PIPELINE_VERSION,
            )
        )

        print(
            "Processed customers : "
            f"{rule_batch_result['metadata']['processed_records']}"
        )

        # Step 2: Isolation Forest batch evaluation.
        print("\nSTEP 2: ISOLATION FOREST BATCH EVALUATION")

        anomaly_batch_result = (
            AnomalyBasedBatchService.evaluate_batch(
                db=db,
                as_of=AS_OF,
                feature_pipeline_version=FEATURE_PIPELINE_VERSION,
            )
        )

        print(
            "Scored customers    : "
            f"{anomaly_batch_result['metadata']['scored_records']}"
        )

        # Step 3: Compare both methods.
        print("\nSTEP 3: METHOD COMPARISON")

        comparison_result = MethodComparisonService.compare(
            rule_batch_result=rule_batch_result,
            anomaly_batch_result=anomaly_batch_result,
            top_n=20,
        )

        print(
            "Compared customers  : "
            f"{comparison_result['metadata']['total_customers_compared']}"
        )

        # Step 4: Evaluate against reviewed outcomes.
        print("\nSTEP 4: REVIEWED OUTCOME EVALUATION")

        result = ReviewedOutcomeEvaluationService.evaluate(
            db=db,
            comparison_result=comparison_result,
        )

        metadata = result["metadata"]

        print("\nREVIEWED OUTCOME SUMMARY")
        print("-" * 70)

        print(
            f"Total customers          : "
            f"{metadata['total_customers']}"
        )

        print(
            f"Reviewed customers       : "
            f"{metadata['reviewed_customers']}"
        )

        print(
            f"Confirmed fraud          : "
            f"{metadata['confirmed_fraud_count']}"
        )

        print(
            f"Confirmed legitimate     : "
            f"{metadata['confirmed_legitimate_count']}"
        )

        print(
            f"Inconclusive             : "
            f"{metadata['inconclusive_count']}"
        )

        print(
            f"Unreviewed               : "
            f"{metadata['unreviewed_count']}"
        )

        print(
            f"Binary labeled           : "
            f"{metadata['binary_labeled_count']}"
        )

        print(
            f"Review coverage          : "
            f"{metadata['review_coverage']:.4f}"
        )

        print(
            f"Labels used for training : "
            f"{metadata['labels_used_for_training']}"
        )

        # Step 5: Validate actual evaluation results.
        assert metadata["total_customers"] == 300
        assert metadata["reviewed_customers"] == 45

        assert metadata["confirmed_fraud_count"] == 20
        assert metadata["confirmed_legitimate_count"] == 21
        assert metadata["inconclusive_count"] == 4

        assert metadata["unreviewed_count"] == 255
        assert metadata["binary_labeled_count"] == 41

        assert len(result["results"]) == 300
        assert result["results"]["customer_id"].is_unique

        assert (
            metadata["labels_used_for_training"]
            is False
        )

        assert (
            metadata["evaluation_status"]
            == "completed"
        )

        print("\n" + "=" * 70)
        print(
            "ALL REVIEWED OUTCOME EVALUATION TESTS PASSED"
        )
        print("=" * 70)

    finally:
        db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

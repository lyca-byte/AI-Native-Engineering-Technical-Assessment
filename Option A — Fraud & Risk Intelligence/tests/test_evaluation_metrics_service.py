
from datetime import datetime, timezone

import pandas as pd
import pytest

from app.database.connection import SessionLocal
from app.anomaly_detection.anomaly_dataset_service import (
    FEATURE_PIPELINE_VERSION,
)
from app.evaluation.evaluation_metrics_service import (
    EvaluationMetricsService,
)
from app.evaluation.reviewed_outcome_evaluation_service import (
    ReviewedOutcomeEvaluationService,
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


# ------------------------------------------------------
# 1. Controlled evaluation data
# ------------------------------------------------------

def create_evaluation_result():
    """
    Create controlled evaluation data.

    Binary labels:
    - 3 confirmed fraud
    - 3 confirmed legitimate

    Excluded labels:
    - 1 inconclusive
    - 1 unreviewed
    """

    results = pd.DataFrame(
        [
            {
                "customer_id": "CUST0001",
                "risk_score": 40,
                "is_anomaly": True,
                "outcome_group": "confirmed_fraud",
            },
            {
                "customer_id": "CUST0002",
                "risk_score": 35,
                "is_anomaly": True,
                "outcome_group": "confirmed_fraud",
            },
            {
                "customer_id": "CUST0003",
                "risk_score": 20,
                "is_anomaly": True,
                "outcome_group": "confirmed_fraud",
            },
            {
                "customer_id": "CUST0004",
                "risk_score": 40,
                "is_anomaly": True,
                "outcome_group": "confirmed_legitimate",
            },
            {
                "customer_id": "CUST0005",
                "risk_score": 10,
                "is_anomaly": True,
                "outcome_group": "confirmed_legitimate",
            },
            {
                "customer_id": "CUST0006",
                "risk_score": 20,
                "is_anomaly": False,
                "outcome_group": "confirmed_legitimate",
            },
            {
                "customer_id": "CUST0007",
                "risk_score": 50,
                "is_anomaly": True,
                "outcome_group": "inconclusive",
            },
            {
                "customer_id": "CUST0008",
                "risk_score": 0,
                "is_anomaly": False,
                "outcome_group": "unreviewed",
            },
        ]
    )

    return {
        "results": results,
        "metadata": {
            "evaluation_as_of": AS_OF.isoformat(),
            "total_customers": 8,
            "confirmed_fraud_count": 3,
            "confirmed_legitimate_count": 3,
            "inconclusive_count": 1,
            "unreviewed_count": 1,
            "binary_labeled_count": 6,
            "labels_used_for_training": False,
            "evaluation_status": "completed",
        },
    }


# ------------------------------------------------------
# 2. Basic metric calculation
# ------------------------------------------------------

def test_calculate_binary_metrics():
    actual = pd.Series(
        [True, True, True, False, False, False]
    )

    predicted = pd.Series(
        [True, True, False, True, False, False]
    )

    result = (
        EvaluationMetricsService._calculate_binary_metrics(
            actual=actual,
            predicted=predicted,
        )
    )

    assert result["sample_count"] == 6

    assert result["confusion_matrix"] == {
        "true_positive": 2,
        "true_negative": 2,
        "false_positive": 1,
        "false_negative": 1,
    }

    assert result["precision"] == pytest.approx(2 / 3)
    assert result["recall"] == pytest.approx(2 / 3)
    assert result["f1_score"] == pytest.approx(2 / 3)
    assert result["accuracy"] == pytest.approx(2 / 3)
    assert result["specificity"] == pytest.approx(2 / 3)


# ------------------------------------------------------
# 3. Evaluate both methods
# ------------------------------------------------------

def test_evaluate_both_methods():
    result = EvaluationMetricsService.evaluate(
        create_evaluation_result()
    )

    rule_metrics = result["rule_based"]["metrics"]
    anomaly_metrics = result["isolation_forest"]["metrics"]

    # Rule-Based:
    # TP=2, TN=2, FP=1, FN=1.
    assert rule_metrics["sample_count"] == 6

    assert rule_metrics["confusion_matrix"] == {
        "true_positive": 2,
        "true_negative": 2,
        "false_positive": 1,
        "false_negative": 1,
    }

    assert rule_metrics["precision"] == pytest.approx(2 / 3)
    assert rule_metrics["recall"] == pytest.approx(2 / 3)
    assert rule_metrics["f1_score"] == pytest.approx(2 / 3)
    assert rule_metrics["accuracy"] == pytest.approx(2 / 3)
    assert rule_metrics["specificity"] == pytest.approx(2 / 3)

    # Isolation Forest:
    # TP=3, TN=1, FP=2, FN=0.
    assert anomaly_metrics["sample_count"] == 6

    assert anomaly_metrics["confusion_matrix"] == {
        "true_positive": 3,
        "true_negative": 1,
        "false_positive": 2,
        "false_negative": 0,
    }

    assert anomaly_metrics["precision"] == pytest.approx(3 / 5)
    assert anomaly_metrics["recall"] == pytest.approx(1.0)
    assert anomaly_metrics["f1_score"] == pytest.approx(3 / 4)
    assert anomaly_metrics["accuracy"] == pytest.approx(4 / 6)
    assert anomaly_metrics["specificity"] == pytest.approx(1 / 3)


def test_evaluate_excludes_inconclusive_and_unreviewed():
    result = EvaluationMetricsService.evaluate(
        create_evaluation_result()
    )

    metadata = result["metadata"]

    assert metadata["total_customers"] == 8
    assert metadata["binary_labeled_count"] == 6

    assert metadata["confirmed_fraud_count"] == 3
    assert metadata["confirmed_legitimate_count"] == 3

    assert metadata["excluded_inconclusive_count"] == 1
    assert metadata["excluded_unreviewed_count"] == 1

    assert (
        result["rule_based"]["metrics"]["sample_count"]
        == 6
    )

    assert (
        result["isolation_forest"]["metrics"]["sample_count"]
        == 6
    )


def test_evaluate_uses_existing_rule_category_threshold():
    result = EvaluationMetricsService.evaluate(
        create_evaluation_result()
    )

    assert (
        result["rule_based"]["classification_threshold"]
        == "risk_score >= 30"
    )

    assert (
        result["rule_based"]["threshold_basis"]
        == "Existing Medium risk category boundary."
    )


def test_evaluate_uses_isolation_forest_prediction():
    result = EvaluationMetricsService.evaluate(
        create_evaluation_result()
    )

    assert (
        result["isolation_forest"]["classification_threshold"]
        == "Isolation Forest predict() == -1"
    )


# ------------------------------------------------------
# 4. Input validation
# ------------------------------------------------------

def test_evaluate_rejects_invalid_evaluation_result():
    with pytest.raises(
        TypeError,
        match="dictionary",
    ):
        EvaluationMetricsService.evaluate([])


def test_evaluate_rejects_incomplete_metadata():
    evaluation_result = create_evaluation_result()
    evaluation_result["metadata"]["evaluation_status"] = "failed"

    with pytest.raises(
        ValueError,
        match="must be completed",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


def test_evaluate_rejects_labels_used_for_training():
    evaluation_result = create_evaluation_result()
    evaluation_result["metadata"]["labels_used_for_training"] = True

    with pytest.raises(
        ValueError,
        match="must not be used for model training",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


def test_evaluate_rejects_duplicate_customer_ids():
    evaluation_result = create_evaluation_result()

    evaluation_result["results"] = pd.concat(
        [
            evaluation_result["results"],
            evaluation_result["results"].iloc[[0]],
        ],
        ignore_index=True,
    )

    with pytest.raises(
        ValueError,
        match="must be unique",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


def test_evaluate_rejects_unknown_outcome_group():
    evaluation_result = create_evaluation_result()

    evaluation_result["results"].loc[
        0,
        "outcome_group",
    ] = "unknown"

    with pytest.raises(
        ValueError,
        match="unknown outcome groups",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


def test_evaluate_rejects_missing_risk_score():
    evaluation_result = create_evaluation_result()

    evaluation_result["results"].loc[
        0,
        "risk_score",
    ] = float("nan")

    with pytest.raises(
        ValueError,
        match="missing risk scores",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


def test_evaluate_rejects_non_finite_risk_score():
    evaluation_result = create_evaluation_result()

    evaluation_result["results"]["risk_score"] = (
        evaluation_result["results"]["risk_score"].astype(float)
    )

    evaluation_result["results"].loc[
        0,
        "risk_score",
    ] = float("inf")

    with pytest.raises(
        ValueError,
        match="finite numeric values",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


def test_evaluate_rejects_non_boolean_anomaly_labels():
    evaluation_result = create_evaluation_result()

    evaluation_result["results"] = (
        evaluation_result["results"].astype(
            {"is_anomaly": object}
        )
    )

    evaluation_result["results"].at[
        0,
        "is_anomaly",
    ] = "True"

    with pytest.raises(
        ValueError,
        match="must be boolean",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


def test_evaluate_rejects_empty_binary_labels():
    evaluation_result = create_evaluation_result()

    evaluation_result["results"]["outcome_group"] = (
        "inconclusive"
    )

    with pytest.raises(
        ValueError,
        match="No confirmed binary",
    ):
        EvaluationMetricsService.evaluate(evaluation_result)


# ------------------------------------------------------
# 5. Real database integration
# ------------------------------------------------------

def test_evaluation_metrics_with_real_data():
    db = SessionLocal()

    try:
        print("\n" + "=" * 70)
        print("RISK LENS - EVALUATION METRICS")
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

        # Step 4: Join reviewed outcomes.
        print("\nSTEP 4: REVIEWED OUTCOME EVALUATION")

        evaluation_result = (
            ReviewedOutcomeEvaluationService.evaluate(
                db=db,
                comparison_result=comparison_result,
            )
        )

        evaluation_metadata = evaluation_result["metadata"]

        print(
            "Confirmed fraud      : "
            f"{evaluation_metadata['confirmed_fraud_count']}"
        )

        print(
            "Confirmed legitimate : "
            f"{evaluation_metadata['confirmed_legitimate_count']}"
        )

        print(
            "Inconclusive          : "
            f"{evaluation_metadata['inconclusive_count']}"
        )

        print(
            "Unreviewed            : "
            f"{evaluation_metadata['unreviewed_count']}"
        )

        # Step 5: Calculate metrics.
        print("\nSTEP 5: EVALUATION METRICS")

        metrics_result = EvaluationMetricsService.evaluate(
            evaluation_result
        )

        metadata = metrics_result["metadata"]

        print(
            f"\nBinary labeled customers : "
            f"{metadata['binary_labeled_count']}"
        )

        for method_name in (
            "rule_based",
            "isolation_forest",
        ):
            method_result = metrics_result[method_name]
            metrics = method_result["metrics"]

            print("\n" + "-" * 70)
            print(method_name.upper())
            print("-" * 70)

            print(
                "Classification threshold : "
                f"{method_result['classification_threshold']}"
            )

            print(
                "Sample count              : "
                f"{metrics['sample_count']}"
            )

            print("Confusion matrix:")

            for key, value in metrics[
                "confusion_matrix"
            ].items():
                print(f"  {key:20}: {value}")

            print(
                f"Precision                 : {metrics['precision']:.4f}"
            )

            print(
                f"Recall                    : {metrics['recall']:.4f}"
            )

            print(
                f"F1-score                  : {metrics['f1_score']:.4f}"
            )

            print(
                f"Accuracy                  : {metrics['accuracy']:.4f}"
            )

            print(
                f"Specificity               : {metrics['specificity']:.4f}"
            )

        # Step 6: Validate actual dataset counts.
        assert metadata["total_customers"] == 300

        assert metadata["binary_labeled_count"] == 41

        assert metadata["confirmed_fraud_count"] == 20
        assert metadata["confirmed_legitimate_count"] == 21

        assert metadata["excluded_inconclusive_count"] == 4
        assert metadata["excluded_unreviewed_count"] == 255

        assert (
            metrics_result["rule_based"]["metrics"]["sample_count"]
            == 41
        )

        assert (
            metrics_result["isolation_forest"]["metrics"]["sample_count"]
            == 41
        )

        # Every binary-labeled customer must be accounted for.
        for method_name in (
            "rule_based",
            "isolation_forest",
        ):
            confusion_matrix = metrics_result[
                method_name
            ]["metrics"]["confusion_matrix"]

            assert sum(
                confusion_matrix.values()
            ) == 41

        assert metadata["labels_used_for_training"] is False
        assert metadata["evaluation_status"] == "completed"

        print("\n" + "=" * 70)
        print("ALL EVALUATION METRICS TESTS PASSED")
        print("=" * 70)

    finally:
        db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])


from datetime import datetime, timezone

import pytest

from app.database.connection import SessionLocal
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
from app.evaluation.reviewed_outcome_evaluation_service import (
    ReviewedOutcomeEvaluationService,
)
from app.evaluation.false_negative_analysis_service import (
    FalseNegativeAnalysisService,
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
# 1. Real database integration
# ------------------------------------------------------

def test_false_negative_analysis_with_real_data():
    db = SessionLocal()

    try:
        print("\n" + "=" * 70)
        print("RISK LENS - FALSE NEGATIVE ANALYSIS")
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

        rule_metadata = rule_batch_result["metadata"]

        print(
            "Processed customers : "
            f"{rule_metadata['processed_records']}"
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

        anomaly_metadata = anomaly_batch_result["metadata"]

        print(
            "Scored customers    : "
            f"{anomaly_metadata['scored_records']}"
        )

        # Step 3: Compare both methods.
        print("\nSTEP 3: METHOD COMPARISON")

        comparison_result = MethodComparisonService.compare(
            rule_batch_result=rule_batch_result,
            anomaly_batch_result=anomaly_batch_result,
            top_n=20,
        )

        comparison_metadata = comparison_result["metadata"]

        print(
            "Compared customers  : "
            f"{comparison_metadata['total_customers_compared']}"
        )

        # Step 4: Evaluate reviewed outcomes.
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

        # Step 5: Analyze false negatives.
        print("\nSTEP 5: FALSE NEGATIVE ANALYSIS")

        analysis_result = (
            FalseNegativeAnalysisService.analyze(
                evaluation_result
            )
        )

        metadata = analysis_result["metadata"]

        rule_false_negatives = analysis_result[
            "rule_false_negatives"
        ]

        anomaly_false_negatives = analysis_result[
            "anomaly_false_negatives"
        ]

        overlap = analysis_result["overlap"]
        rule_only = analysis_result["rule_only"]
        anomaly_only = analysis_result["anomaly_only"]

        # --------------------------------------------------
        # 2. Validate analysis metadata
        # --------------------------------------------------

        assert metadata["analysis_status"] == "completed"

        assert metadata["labels_used_for_training"] is False

        assert metadata["total_confirmed_fraud"] == 20

        rule_metrics = metadata["rule_based"]
        anomaly_metrics = metadata["isolation_forest"]

        assert (
            len(rule_false_negatives)
            + rule_metrics["true_positive_count"]
            == metadata["total_confirmed_fraud"]
        )

        assert (
            len(anomaly_false_negatives)
            + anomaly_metrics["true_positive_count"]
            == metadata["total_confirmed_fraud"]
        )

        # --------------------------------------------------
        # 3. Validate false negative counts
        # --------------------------------------------------

        # Expected values from Step 8.5.
        assert len(rule_false_negatives) == 12

        assert len(anomaly_false_negatives) == 1

        assert rule_metrics["false_negative_count"] == 12

        assert anomaly_metrics["false_negative_count"] == 1

        assert rule_metrics["true_positive_count"] == 8

        assert anomaly_metrics["true_positive_count"] == 19

        # --------------------------------------------------
        # 4. Validate false negative rates
        # --------------------------------------------------

        total_fraud = metadata["total_confirmed_fraud"]

        rule_fnr = len(rule_false_negatives) / total_fraud

        anomaly_fnr = len(anomaly_false_negatives) / total_fraud

        assert rule_metrics["false_negative_rate"] == pytest.approx(
            12 / 20
        )

        assert anomaly_metrics["false_negative_rate"] == pytest.approx(
            1 / 20
        )

        # --------------------------------------------------
        # 5. Validate overlap and method-only results
        # --------------------------------------------------

        rule_ids = set(
            rule_false_negatives["customer_id"]
        )

        anomaly_ids = set(
            anomaly_false_negatives["customer_id"]
        )

        overlap_ids = set(overlap["customer_id"])

        rule_only_ids = set(rule_only["customer_id"])

        anomaly_only_ids = set(
            anomaly_only["customer_id"]
        )

        assert overlap_ids == rule_ids & anomaly_ids

        assert rule_only_ids == rule_ids - anomaly_ids

        assert anomaly_only_ids == anomaly_ids - rule_ids

        assert not (rule_only_ids & anomaly_only_ids)

        assert rule_ids == overlap_ids | rule_only_ids

        assert anomaly_ids == overlap_ids | anomaly_only_ids

        # --------------------------------------------------
        # 6. Validate preserved Rule-Based evidence
        # --------------------------------------------------

        required_evidence_columns = {
            "triggered_rules",
            "reason_codes",
            "insufficient_evidence_rules",
            "evidence",
        }

        assert required_evidence_columns.issubset(
            set(rule_false_negatives.columns)
        )

        # --------------------------------------------------
        # 7. Display actual results
        # --------------------------------------------------

        print("\n" + "-" * 70)
        print("FALSE NEGATIVE SUMMARY")
        print("-" * 70)

        print(
            f"Confirmed fraud customers : {total_fraud}"
        )

        print(
            f"Rule-Based false negatives : "
            f"{len(rule_false_negatives)}"
        )

        print(
            f"Rule-Based true positives  : "
            f"{rule_metrics['true_positive_count']}"
        )

        print(
            f"Rule-Based false negative rate : "
            f"{rule_fnr:.4f} ({rule_fnr:.2%})"
        )

        print(
            f"\nIsolation Forest false negatives : "
            f"{len(anomaly_false_negatives)}"
        )

        print(
            f"Isolation Forest true positives  : "
            f"{anomaly_metrics['true_positive_count']}"
        )

        print(
            f"Isolation Forest false negative rate : "
            f"{anomaly_fnr:.4f} ({anomaly_fnr:.2%})"
        )

        print(
            f"\nOverlap customers     : {len(overlap)}"
        )

        print(
            f"Rule-Based only       : {len(rule_only)}"
        )

        print(
            f"Isolation Forest only : {len(anomaly_only)}"
        )

        # --------------------------------------------------
        # 8. Display Rule-Based false negative details
        # --------------------------------------------------

        print("\n" + "-" * 70)
        print("RULE-BASED FALSE NEGATIVE CUSTOMERS")
        print("-" * 70)

        print(
            rule_false_negatives[
                [
                    "customer_id",
                    "rule_rank",
                    "risk_score",
                    "risk_category",
                    "triggered_rules",
                    "reason_codes",
                ]
            ].to_string(index=False)
        )

        # --------------------------------------------------
        # 9. Display Isolation Forest false negative details
        # --------------------------------------------------

        print("\n" + "-" * 70)
        print("ISOLATION FOREST FALSE NEGATIVE CUSTOMERS")
        print("-" * 70)

        print(
            anomaly_false_negatives[
                [
                    "customer_id",
                    "anomaly_rank",
                    "anomaly_score",
                    "is_anomaly",
                ]
            ].to_string(index=False)
        )

        # --------------------------------------------------
        # 10. Display overlap
        # --------------------------------------------------

        print("\n" + "-" * 70)
        print("FALSE NEGATIVE OVERLAP")
        print("-" * 70)

        print(
            overlap[
                [
                    "customer_id",
                    "rule_rank",
                    "anomaly_rank",
                    "risk_score",
                    "anomaly_score",
                ]
            ].to_string(index=False)
        )

        print("\nFALSE NEGATIVE ANALYSIS INTEGRATION PASSED")

    finally:
        db.close()


# ------------------------------------------------------
# 11. Run test directly
# ------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

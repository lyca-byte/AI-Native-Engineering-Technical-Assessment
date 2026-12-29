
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
from app.evaluation.false_positive_analysis_service import (
    FalsePositiveAnalysisService,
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

def test_false_positive_analysis_with_real_data():
    db = SessionLocal()

    try:
        print("\n" + "=" * 70)
        print("RISK LENS - FALSE POSITIVE ANALYSIS")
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

        # Step 5: Analyze false positives.
        print("\nSTEP 5: FALSE POSITIVE ANALYSIS")

        analysis_result = (
            FalsePositiveAnalysisService.analyze(
                evaluation_result
            )
        )

        metadata = analysis_result["metadata"]

        rule_false_positives = analysis_result[
            "rule_false_positives"
        ]

        anomaly_false_positives = analysis_result[
            "anomaly_false_positives"
        ]

        overlap = analysis_result["overlap"]
        rule_only = analysis_result["rule_only"]
        anomaly_only = analysis_result["anomaly_only"]

        # --------------------------------------------------
        # 2. Validate analysis metadata
        # --------------------------------------------------

        assert metadata["analysis_status"] == "completed"

        assert metadata["labels_used_for_training"] is False

        assert metadata["total_confirmed_legitimate"] == 21

        assert (
            len(rule_false_positives)
            + metadata["rule_based"]["true_negative_count"]
            == metadata["total_confirmed_legitimate"]
        )

        assert (
            len(anomaly_false_positives)
            + metadata["isolation_forest"]["true_negative_count"]
            == metadata["total_confirmed_legitimate"]
        )

        # --------------------------------------------------
        # 3. Validate false positive counts
        # --------------------------------------------------

        # Expected values from Step 8.5.
        assert len(rule_false_positives) == 3

        assert len(anomaly_false_positives) == 13

        # --------------------------------------------------
        # 4. Validate overlap and method-only results
        # --------------------------------------------------

        rule_ids = set(
            rule_false_positives["customer_id"]
        )

        anomaly_ids = set(
            anomaly_false_positives["customer_id"]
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
        # 5. Validate preserved Rule-Based evidence
        # --------------------------------------------------

        required_evidence_columns = {
            "triggered_rules",
            "reason_codes",
            "insufficient_evidence_rules",
            "evidence",
        }

        assert required_evidence_columns.issubset(
            set(rule_false_positives.columns)
        )

        # --------------------------------------------------
        # 6. Display actual results
        # --------------------------------------------------

        total_legitimate = metadata[
            "total_confirmed_legitimate"
        ]

        rule_fp_count = len(rule_false_positives)

        anomaly_fp_count = len(anomaly_false_positives)

        rule_fpr = rule_fp_count / total_legitimate

        anomaly_fpr = anomaly_fp_count / total_legitimate

        print("\n" + "-" * 70)
        print("FALSE POSITIVE SUMMARY")
        print("-" * 70)

        print(
            f"Confirmed legitimate customers : {total_legitimate}"
        )

        print(
            f"Rule-Based false positives     : "
            f"{rule_fp_count}"
        )

        print(
            f"Rule-Based false positive rate : "
            f"{rule_fpr:.4f} ({rule_fpr:.2%})"
        )

        print(
            f"Isolation Forest false positives : "
            f"{anomaly_fp_count}"
        )

        print(
            f"Isolation Forest false positive rate : "
            f"{anomaly_fpr:.4f} ({anomaly_fpr:.2%})"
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
        # 7. Display Rule-Based false positive details
        # --------------------------------------------------

        print("\n" + "-" * 70)
        print("RULE-BASED FALSE POSITIVE CUSTOMERS")
        print("-" * 70)

        print(
            rule_false_positives[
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
        # 8. Display Isolation Forest false positive details
        # --------------------------------------------------

        print("\n" + "-" * 70)
        print("ISOLATION FOREST FALSE POSITIVE CUSTOMERS")
        print("-" * 70)

        print(
            anomaly_false_positives[
                [
                    "customer_id",
                    "anomaly_rank",
                    "anomaly_score",
                    "is_anomaly",
                ]
            ].to_string(index=False)
        )

        # --------------------------------------------------
        # 9. Display overlap
        # --------------------------------------------------

        print("\n" + "-" * 70)
        print("FALSE POSITIVE OVERLAP")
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

        print("\nFALSE POSITIVE ANALYSIS INTEGRATION PASSED")


    finally:
        db.close()


# ------------------------------------------------------
# 10. Run test directly
# ------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

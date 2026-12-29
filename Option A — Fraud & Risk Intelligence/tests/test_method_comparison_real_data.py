
from datetime import datetime, timezone

import pytest

from app.anomaly_detection.anomaly_dataset_service import (
    FEATURE_PIPELINE_VERSION,
)
from app.database.connection import SessionLocal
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

TOP_N = 20


def test_method_comparison_with_real_data():
    db = SessionLocal()

    try:
        print("\n" + "=" * 70)
        print("RISK LENS - REAL DATA METHOD COMPARISON")
        print("=" * 70)

        # --------------------------------------------------
        # 1. Run Rule-Based batch evaluation
        # --------------------------------------------------

        print("\nSTEP 1: RULE-BASED BATCH EVALUATION")

        rule_batch_result = (
            RuleBasedBatchService.evaluate_batch(
                db=db,
                as_of=AS_OF,
                feature_pipeline_version=FEATURE_PIPELINE_VERSION,
            )
        )

        rule_count = len(rule_batch_result["results"])

        print(f"Processed customers : {rule_count}")
        print(
            "Method version      : "
            f"{rule_batch_result['metadata']['method_version']}"
        )

        # --------------------------------------------------
        # 2. Run Isolation Forest batch evaluation
        # --------------------------------------------------

        print("\nSTEP 2: ISOLATION FOREST BATCH EVALUATION")

        anomaly_batch_result = (
            AnomalyBasedBatchService.evaluate_batch(
                db=db,
                as_of=AS_OF,
                feature_pipeline_version=FEATURE_PIPELINE_VERSION,
            )
        )

        anomaly_count = len(
            anomaly_batch_result["ranking"]
        )

        print(f"Scored customers    : {anomaly_count}")
        print(
            "Model version       : "
            f"{anomaly_batch_result['metadata']['model_version']}"
        )

        # --------------------------------------------------
        # 3. Compare both methods
        # --------------------------------------------------

        print("\nSTEP 3: METHOD COMPARISON")

        comparison_result = MethodComparisonService.compare(
            rule_batch_result=rule_batch_result,
            anomaly_batch_result=anomaly_batch_result,
            top_n=TOP_N,
        )

        comparison = comparison_result["comparison"]
        metadata = comparison_result["metadata"]

        print(
            f"Customers compared : "
            f"{metadata['total_customers_compared']}"
        )

        print(
            f"Top-N               : "
            f"{metadata['effective_top_n']}"
        )

        print(
            f"Overlap             : "
            f"{metadata['overlap_count']}"
        )

        print(
            f"Rule-Based only     : "
            f"{metadata['rule_only_count']}"
        )

        print(
            f"Anomaly-Based only  : "
            f"{metadata['anomaly_only_count']}"
        )

        print(
            f"Jaccard similarity  : "
            f"{metadata['jaccard_similarity']:.4f}"
        )

        # --------------------------------------------------
        # 4. Display top Rule-Based customers
        # --------------------------------------------------

        print("\nSTEP 4: TOP RULE-BASED CUSTOMERS")
        print("-" * 70)

        rule_columns = [
            "rule_rank",
            "customer_id",
            "risk_score",
            "risk_category",
        ]

        print(
            comparison_result["top_rule_based"][
                rule_columns
            ].to_string(index=False)
        )

        # --------------------------------------------------
        # 5. Display top Isolation Forest customers
        # --------------------------------------------------

        print("\nSTEP 5: TOP ISOLATION FOREST CUSTOMERS")
        print("-" * 70)

        anomaly_columns = [
            "anomaly_rank",
            "customer_id",
            "anomaly_score",
            "is_anomaly",
        ]

        print(
            comparison_result["top_anomaly_based"][
                anomaly_columns
            ].sort_values(
                "anomaly_rank"
            ).to_string(index=False)
        )

        # --------------------------------------------------
        # 6. Display overlap
        # --------------------------------------------------

        print("\nSTEP 6: TOP-N OVERLAP")
        print("-" * 70)

        if comparison_result["overlap"].empty:
            print("No overlapping customers.")
        else:
            overlap_columns = [
                "customer_id",
                "rule_rank",
                "anomaly_rank",
                "risk_score",
                "anomaly_score",
                "rank_difference",
            ]

            print(
                comparison_result["overlap"][
                    overlap_columns
                ].sort_values(
                    "rule_rank"
                ).to_string(index=False)
            )

        # --------------------------------------------------
        # 7. Display method-specific customers
        # --------------------------------------------------

        print("\nSTEP 7: RULE-BASED ONLY")
        print("-" * 70)

        if comparison_result["rule_only"].empty:
            print("No Rule-Based-only customers.")
        else:
            print(
                comparison_result["rule_only"][
                    ["customer_id", "rule_rank", "anomaly_rank"]
                ].to_string(index=False)
            )

        print("\nSTEP 8: ISOLATION FOREST ONLY")
        print("-" * 70)

        if comparison_result["anomaly_only"].empty:
            print("No Isolation Forest-only customers.")
        else:
            print(
                comparison_result["anomaly_only"][
                    ["customer_id", "rule_rank", "anomaly_rank"]
                ].to_string(index=False)
            )

        # --------------------------------------------------
        # 9. Validate integration results
        # --------------------------------------------------

        assert rule_count == 300
        assert anomaly_count == 300

        assert len(comparison) == 300
        assert comparison["customer_id"].is_unique

        assert len(
            comparison_result["top_rule_based"]
        ) == TOP_N

        assert len(
            comparison_result["top_anomaly_based"]
        ) == TOP_N

        assert (
            metadata["total_customers_compared"]
            == 300
        )

        assert (
            metadata["effective_top_n"]
            == TOP_N
        )

        assert (
            metadata["overlap_count"]
            + metadata["rule_only_count"]
            == TOP_N
        )

        assert (
            metadata["overlap_count"]
            + metadata["anomaly_only_count"]
            == TOP_N
        )

        assert 0 <= metadata["jaccard_similarity"] <= 1

        assert (
            metadata["comparison_status"]
            == "completed"
        )

        print("\n" + "=" * 70)
        print("ALL REAL DATA METHOD COMPARISON TESTS PASSED")
        print("=" * 70)

    finally:
        db.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

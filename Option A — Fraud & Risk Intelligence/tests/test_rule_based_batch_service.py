
from collections import Counter
from datetime import datetime, timezone

from app.database.connection import SessionLocal
from app.evaluation.rule_based_batch_service import (
    RuleBasedBatchService,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0, tzinfo=timezone.utc
)

FEATURE_PIPELINE_VERSION = "feature_pipeline_v1.0"
RISK_METHOD_VERSION = "rules_v1.0"


def run_tests():
    print("STARTING RULE-BASED BATCH SERVICE TEST")
    print("=" * 70)

    db = SessionLocal()

    try:
        # TEST 1: RUN BATCH EVALUATION
        print("\nTEST 1: RUN BATCH EVALUATION")

        batch_result = RuleBasedBatchService.evaluate_batch(
            db=db,
            as_of=AS_OF,
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        )

        results = batch_result["results"]
        metadata = batch_result["metadata"]

        assert len(results) == 300
        assert metadata["processed_records"] == 300

        print(f"Customers processed: {len(results)}")

        # TEST 2: METADATA VALIDATION
        print("\nTEST 2: METADATA VALIDATION")

        assert metadata["feature_pipeline_version"] == (
            FEATURE_PIPELINE_VERSION
        )
        assert metadata["method_version"] == RISK_METHOD_VERSION
        assert metadata["as_of"] == AS_OF.isoformat()
        assert metadata["rules_per_customer"] == 5
        assert metadata["total_rule_evaluations"] == 1500
        assert metadata["evaluation_status"] == "completed"

        print("Batch metadata is valid.")
        print(f"Method version: {metadata['method_version']}")
        print(
            f"Total rule evaluations: "
            f"{metadata['total_rule_evaluations']}"
        )

        # TEST 3: CUSTOMER UNIQUENESS AND ORDERING
        print("\nTEST 3: CUSTOMER UNIQUENESS AND ORDERING")

        customer_ids = [
            result["customer_id"]
            for result in results
        ]

        assert len(customer_ids) == len(set(customer_ids))
        assert customer_ids == sorted(customer_ids)

        print("Customer IDs are unique and sorted.")

        # TEST 4: RISK RESULT VALIDATION
        print("\nTEST 4: RISK RESULT VALIDATION")

        category_counts = Counter()
        score_distribution = Counter()

        for result in results:
            assert 0 <= result["risk_score"] <= 100

            assert result["risk_category"] in {
                "Low",
                "Medium",
                "High",
                "Critical",
            }

            assert result["method_version"] == RISK_METHOD_VERSION
            assert result["as_of"] == AS_OF
            assert result["is_probability"] is False
            assert result["total_rules"] == 5

            category_counts[result["risk_category"]] += 1
            score_distribution[result["risk_score"]] += 1

        print("All customer risk results passed validation.")

        # TEST 5: SCORE AGGREGATION CONSISTENCY
        print("\nTEST 5: SCORE AGGREGATION CONSISTENCY")

        for result in results:
            triggered_weight = sum(
                result["evidence"][rule_code]["weight"]
                for rule_code in result["triggered_rules"]
            )

            assert result["risk_score"] == min(
                100,
                triggered_weight,
            )

        print("All risk scores match their triggered rule weights.")

        # TEST 6: RISK CATEGORY DISTRIBUTION
        print("\nTEST 6: RISK CATEGORY DISTRIBUTION")

        for category in ["Low", "Medium", "High", "Critical"]:
            print(
                f"{category}: {category_counts[category]}"
            )

        assert sum(category_counts.values()) == 300

        # TEST 7: RISK SCORE DISTRIBUTION
        print("\nTEST 7: RISK SCORE DISTRIBUTION")

        print(
            f"Customers with score 0: "
            f"{score_distribution[0]}"
        )

        print(
            f"Customers with non-zero score: "
            f"{300 - score_distribution[0]}"
        )

        print("\nALL RULE-BASED BATCH SERVICE TESTS PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    run_tests()

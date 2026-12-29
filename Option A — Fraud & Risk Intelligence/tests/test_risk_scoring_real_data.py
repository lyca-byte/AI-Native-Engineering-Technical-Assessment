
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models import CustomerFeature, CustomerProfile

from app.risk_scoring.rule_evaluation_service import evaluate_rules
from app.risk_scoring.risk_score_aggregation_service import (
    RiskScoreAggregationService,
)

from app.risk_scoring.transaction_spike_rule import TransactionSpikeRule
from app.risk_scoring.failed_login_rule import FailedLoginRule
from app.risk_scoring.new_device_rule import NewDeviceRule
from app.risk_scoring.unusual_transaction_amount_rule import (
    UnusualTransactionAmountRule,
)
from app.risk_scoring.shared_device_rule import SharedDeviceRule


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0, tzinfo=timezone.utc
)

FEATURE_PIPELINE_VERSION = "feature_pipeline_v1.0"
RISK_METHOD_VERSION = "rules_v1.0"

RULE_SERVICES = [
    TransactionSpikeRule,
    FailedLoginRule,
    NewDeviceRule,
    UnusualTransactionAmountRule,
    SharedDeviceRule,
]


def normalize_database_datetime(value: datetime) -> datetime:
    """
    Restore UTC timezone information for timestamps read from SQLite.

    SQLite does not preserve timezone information when reading
    DateTime(timezone=True) columns through the default SQLAlchemy
    SQLite datetime handling.

    RiskLens stores and interprets these timestamps using UTC.
    """
    if not isinstance(value, datetime):
        raise TypeError("Database timestamp must be a datetime object.")

    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def run_tests():
    print("STARTING REAL DATA RISK SCORING PIPELINE TEST")
    print("=" * 70)

    db = SessionLocal()

    try:
        # TEST 1: LOAD CUSTOMERS
        print("\nTEST 1: LOAD CUSTOMERS")

        customers = db.scalars(
            select(CustomerProfile).order_by(
                CustomerProfile.customer_id
            )
        ).all()

        customer_ids = [
            customer.customer_id for customer in customers
        ]

        assert len(customer_ids) == 300
        assert len(set(customer_ids)) == 300

        print(f"Customers loaded: {len(customer_ids)}")
        print("All customer IDs are unique.")

        # TEST 2: LOAD PERSISTED FEATURE SNAPSHOTS
        print("\nTEST 2: LOAD FEATURE SNAPSHOTS")

        snapshot_query = select(CustomerFeature).where(
            CustomerFeature.as_of == AS_OF,
            CustomerFeature.feature_pipeline_version
            == FEATURE_PIPELINE_VERSION,
        )

        snapshots = db.scalars(snapshot_query).all()

        snapshots_by_customer = {
            snapshot.customer_id: snapshot
            for snapshot in snapshots
        }

        assert len(snapshots) == 300
        assert len(snapshots_by_customer) == 300
        assert set(snapshots_by_customer) == set(customer_ids)

        print(f"Feature snapshots loaded: {len(snapshots)}")
        print(f"Feature pipeline version: {FEATURE_PIPELINE_VERSION}")
        print("All customers have a matching feature snapshot.")

        # TEST 3: EVALUATE ALL FIVE REAL RULES
        print("\nTEST 3: EVALUATE FIVE REAL RISK RULES")

        rule_status_counts = Counter()
        risk_category_counts = Counter()
        risk_score_distribution = Counter()

        total_triggered_rules = 0
        total_insufficient_rules = 0
        processed_customers = 0

        risk_results = []

        for index, customer_id in enumerate(
            customer_ids, start=1
        ):
            snapshot = snapshots_by_customer[customer_id]

            snapshot_as_of = normalize_database_datetime(
                snapshot.as_of
            )

            feature_snapshot = {
                "customer_id": snapshot.customer_id,
                "as_of": snapshot_as_of,
                "features": snapshot.features,
                "feature_status": snapshot.feature_status,
            }

            evaluation_result = evaluate_rules(
                db=db,
                customer_id=customer_id,
                feature_snapshot=feature_snapshot,
                as_of=AS_OF,
                rule_services=RULE_SERVICES,
            )

            assert evaluation_result["customer_id"] == customer_id
            assert evaluation_result["as_of"] == AS_OF
            assert evaluation_result["method_version"] == (
                RISK_METHOD_VERSION
            )
            assert evaluation_result["total_rules"] == 5
            assert len(evaluation_result["rule_results"]) == 5

            for rule_result in evaluation_result["rule_results"]:
                rule_status_counts[
                    rule_result["status"]
                ] += 1

            # TEST 4: AGGREGATE RISK SCORE
            risk_result = RiskScoreAggregationService.aggregate(
                evaluation_result
            )

            assert risk_result["customer_id"] == customer_id
            assert risk_result["as_of"] == AS_OF
            assert risk_result["method_version"] == (
                RISK_METHOD_VERSION
            )
            assert 0 <= risk_result["risk_score"] <= 100
            assert risk_result["risk_category"] in {
                "Low",
                "Medium",
                "High",
                "Critical",
            }
            assert risk_result["is_probability"] is False

            total_triggered_rules += len(
                risk_result["triggered_rules"]
            )

            total_insufficient_rules += len(
                risk_result["insufficient_evidence_rules"]
            )

            risk_category_counts[
                risk_result["risk_category"]
            ] += 1

            risk_score_distribution[
                risk_result["risk_score"]
            ] += 1

            risk_results.append(risk_result)
            processed_customers += 1

            if index % 50 == 0:
                print(
                    f"Processed customers: "
                    f"{index}/{len(customer_ids)}"
                )

        # TEST 5: RULE STATUS SUMMARY
        print("\nTEST 5: RULE STATUS SUMMARY")

        expected_rule_evaluations = len(customer_ids) * 5

        assert sum(rule_status_counts.values()) == (
            expected_rule_evaluations
        )

        print(f"Total rule evaluations: {expected_rule_evaluations}")

        for status in sorted(rule_status_counts):
            print(
                f"{status}: {rule_status_counts[status]}"
            )

        print(
            f"Total triggered rules: {total_triggered_rules}"
        )
        print(
            f"Total insufficient evidence rules: "
            f"{total_insufficient_rules}"
        )

        # TEST 6: RISK CATEGORY DISTRIBUTION
        print("\nTEST 6: RISK CATEGORY DISTRIBUTION")

        for category in ["Low", "Medium", "High", "Critical"]:
            print(
                f"{category}: {risk_category_counts[category]}"
            )

        assert sum(risk_category_counts.values()) == len(
            customer_ids
        )

        # TEST 7: RISK SCORE DISTRIBUTION
        print("\nTEST 7: RISK SCORE DISTRIBUTION")

        print(
            f"Customers with risk score 0: "
            f"{risk_score_distribution[0]}"
        )

        print(
            f"Customers with non-zero risk score: "
            f"{len(customer_ids) - risk_score_distribution[0]}"
        )

        assert len(risk_results) == len(customer_ids)

        # TEST 8: AGGREGATION CONSISTENCY
        print("\nTEST 8: AGGREGATION CONSISTENCY")

        for risk_result in risk_results:
            triggered_weight = sum(
                risk_result["evidence"][rule_code]["weight"]
                for rule_code in risk_result["triggered_rules"]
            )

            expected_score = min(100, triggered_weight)

            assert risk_result["risk_score"] == expected_score

        print("All risk scores match their triggered rule weights.")

        # FINAL SUMMARY
        print("\nFINAL SUMMARY")
        print(f"Customers processed: {processed_customers}")
        print("Rules per customer: 5")
        print(f"Total rule evaluations: {expected_rule_evaluations}")
        print(f"Risk method version: {RISK_METHOD_VERSION}")
        print(
            f"Feature pipeline version: "
            f"{FEATURE_PIPELINE_VERSION}"
        )

        print(
            "\nALL REAL DATA RISK SCORING PIPELINE TESTS PASSED"
        )

    finally:
        db.close()


if __name__ == "__main__":
    run_tests()

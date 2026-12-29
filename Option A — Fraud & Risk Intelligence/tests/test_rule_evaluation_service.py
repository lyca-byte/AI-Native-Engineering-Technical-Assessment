
from datetime import datetime, timezone

from app.risk_scoring.rule_evaluation_service import (
    RuleEvaluationService,
)


UTC = timezone.utc
AS_OF = datetime(2026, 10, 31, 17, 0, 0, tzinfo=UTC)

CUSTOMER_ID = "CUST-TEST-001"

FEATURE_SNAPSHOT = {
    "customer_id": CUSTOMER_ID,
    "as_of": AS_OF,
    "feature_pipeline_version": "feature_pipeline_v1.0",
    "features": {
        "transaction_count_7d": 5,
        "transaction_count_30d": 15,
        "average_transaction_amount_30d": 100000.0,
        "max_transaction_amount_30d": 200000.0,
        "failed_login_count_7d": 3,
        "distinct_devices_30d": 2,
        "new_device_count_7d": 1,
        "distinct_ip_count_30d": 2,
    },
    "feature_status": {},
}


class DummyRule:
    """Simulate a rule service for testing the evaluation contract."""

    RULE_CODE = None
    WEIGHT = None
    STATUS = "not_triggered"

    @classmethod
    def evaluate(cls, db, customer_id, feature_snapshot, as_of):
        return {
            "rule_code": cls.RULE_CODE,
            "status": cls.STATUS,
            "weight": cls.WEIGHT,
            "reason_code": (
                cls.RULE_CODE if cls.STATUS == "triggered" else None
            ),
            "as_of": as_of,
            "evidence": (
                {"actual_value": 5, "threshold": 5}
                if cls.STATUS == "triggered"
                else {}
            ),
        }


class TransactionSpikeRule(DummyRule):
    RULE_CODE = "TRANSACTION_SPIKE"
    WEIGHT = 25
    STATUS = "triggered"


class FailedLoginRule(DummyRule):
    RULE_CODE = "REPEATED_FAILED_LOGINS"
    WEIGHT = 25


class NewDeviceRule(DummyRule):
    RULE_CODE = "NEW_DEVICE_ACTIVITY"
    WEIGHT = 15
    STATUS = "insufficient_evidence"


class UnusualAmountRule(DummyRule):
    RULE_CODE = "UNUSUAL_TRANSACTION_AMOUNT"
    WEIGHT = 20


class SharedDeviceRule(DummyRule):
    RULE_CODE = "SUSPICIOUS_SHARED_DEVICE_PATTERN"
    WEIGHT = 15


RULE_SERVICES = [
    TransactionSpikeRule,
    FailedLoginRule,
    NewDeviceRule,
    UnusualAmountRule,
    SharedDeviceRule,
]


def run_tests():
    print("STARTING RULE EVALUATION SERVICE TEST")
    print("=" * 65)

    print("\nTEST 1: EVALUATE ALL FIVE RULES")

    result = RuleEvaluationService.evaluate_rules(
        db=None,
        customer_id=CUSTOMER_ID,
        feature_snapshot=FEATURE_SNAPSHOT,
        as_of=AS_OF,
        rule_services=RULE_SERVICES,
    )

    assert result["customer_id"] == CUSTOMER_ID
    assert result["total_rules"] == 5
    assert len(result["rule_results"]) == 5

    print("All five rules evaluated.")
    print(f"Total rules: {result['total_rules']}")

    print("\nTEST 2: RULE EVALUATION ORDER")

    expected_order = [
        "TRANSACTION_SPIKE",
        "REPEATED_FAILED_LOGINS",
        "NEW_DEVICE_ACTIVITY",
        "UNUSUAL_TRANSACTION_AMOUNT",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN",
    ]

    actual_order = [
        item["rule_code"]
        for item in result["rule_results"]
    ]

    assert actual_order == expected_order

    print("Rule evaluation order is consistent.")

    print("\nTEST 3: RULE STATUS VALIDATION")

    statuses = {
        item["status"]
        for item in result["rule_results"]
    }

    assert statuses == {
        "triggered",
        "not_triggered",
        "insufficient_evidence",
    }

    print("All three evaluation statuses are supported.")

    print("\nTEST 4: RULE WEIGHT VALIDATION")

    expected_weights = [25, 25, 15, 20, 15]

    actual_weights = [
        item["weight"]
        for item in result["rule_results"]
    ]

    assert actual_weights == expected_weights

    print("All rule weights match the design.")

    print("\nTEST 5: REASON CODE VALIDATION")

    triggered_rules = [
        item
        for item in result["rule_results"]
        if item["status"] == "triggered"
    ]

    non_triggered_rules = [
        item
        for item in result["rule_results"]
        if item["status"] != "triggered"
    ]

    assert all(
        item["reason_code"] == item["rule_code"]
        for item in triggered_rules
    )

    assert all(
        item["reason_code"] is None
        for item in non_triggered_rules
    )

    print("Reason codes correctly follow rule statuses.")

    print("\nTEST 6: SHARED AS_OF TIMESTAMP")

    assert all(
        item["as_of"] == AS_OF
        for item in result["rule_results"]
    )

    assert result["as_of"] == AS_OF

    print("All rules use the same as_of timestamp.")

    print("\nTEST 7: RULE SERVICES WITH DUPLICATES")

    try:
        RuleEvaluationService.evaluate_rules(
            db=None,
            customer_id=CUSTOMER_ID,
            feature_snapshot=FEATURE_SNAPSHOT,
            as_of=AS_OF,
            rule_services=RULE_SERVICES + [TransactionSpikeRule],
        )
        raise AssertionError("Duplicate rules should be rejected.")
    except ValueError:
        print("Duplicate rule services correctly rejected.")

    print("\nTEST 8: MISSING RULE SERVICE")

    try:
        RuleEvaluationService.evaluate_rules(
            db=None,
            customer_id=CUSTOMER_ID,
            feature_snapshot=FEATURE_SNAPSHOT,
            as_of=AS_OF,
            rule_services=RULE_SERVICES[:-1],
        )
        raise AssertionError("Missing rules should be rejected.")
    except ValueError:
        print("Incomplete rule service list correctly rejected.")

    print("\nTEST 9: CUSTOMER ID MISMATCH")

    invalid_snapshot = FEATURE_SNAPSHOT.copy()
    invalid_snapshot["customer_id"] = "CUST-OTHER"

    try:
        RuleEvaluationService.evaluate_rules(
            db=None,
            customer_id=CUSTOMER_ID,
            feature_snapshot=invalid_snapshot,
            as_of=AS_OF,
            rule_services=RULE_SERVICES,
        )
        raise AssertionError("Customer mismatch should be rejected.")
    except ValueError:
        print("Customer ID mismatch correctly rejected.")

    print("\nTEST 10: AS_OF MISMATCH")

    invalid_snapshot = FEATURE_SNAPSHOT.copy()
    invalid_snapshot["as_of"] = datetime(
        2026, 10, 30, 17, 0, 0, tzinfo=UTC
    )

    try:
        RuleEvaluationService.evaluate_rules(
            db=None,
            customer_id=CUSTOMER_ID,
            feature_snapshot=invalid_snapshot,
            as_of=AS_OF,
            rule_services=RULE_SERVICES,
        )
        raise AssertionError("as_of mismatch should be rejected.")
    except ValueError:
        print("as_of mismatch correctly rejected.")

    print("\nTEST 11: NAIVE DATETIME REJECTION")

    try:
        RuleEvaluationService.evaluate_rules(
            db=None,
            customer_id=CUSTOMER_ID,
            feature_snapshot=FEATURE_SNAPSHOT,
            as_of=datetime(2026, 10, 31, 17, 0, 0),
            rule_services=RULE_SERVICES,
        )
        raise AssertionError("Naive datetime should be rejected.")
    except ValueError:
        print("Naive datetime correctly rejected.")

    print("\nTEST 12: METHOD VERSION")

    assert result["method_version"] == "rules_v1.0"

    print("Method version verified.")

    print("\nALL RULE EVALUATION SERVICE TESTS PASSED")


if __name__ == "__main__":
    run_tests()

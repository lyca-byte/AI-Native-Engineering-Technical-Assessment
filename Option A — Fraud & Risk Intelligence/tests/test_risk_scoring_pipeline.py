
from datetime import datetime, timezone

from app.risk_scoring.rule_evaluation_service import evaluate_rules
from app.risk_scoring.risk_score_aggregation_service import (
    RiskScoreAggregationService,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, tzinfo=timezone.utc
)

CUSTOMER_ID = "CUST_PIPELINE_001"

RULES = [
    {
        "code": "TRANSACTION_SPIKE",
        "weight": 25,
    },
    {
        "code": "REPEATED_FAILED_LOGINS",
        "weight": 25,
    },
    {
        "code": "NEW_DEVICE_ACTIVITY",
        "weight": 15,
    },
    {
        "code": "UNUSUAL_TRANSACTION_AMOUNT",
        "weight": 20,
    },
    {
        "code": "SUSPICIOUS_SHARED_DEVICE_PATTERN",
        "weight": 15,
    },
]


def create_mock_rule(rule_code, weight, status):
    class MockRule:
        RULE_CODE = rule_code
        WEIGHT = weight

        @staticmethod
        def evaluate(db, customer_id, feature_snapshot, as_of):
            return {
                "rule_code": rule_code,
                "status": status,
                "weight": weight,
                "reason_code": (
                    rule_code if status == "triggered" else None
                ),
                "as_of": as_of,
                "evidence": (
                    {
                        "customer_id": customer_id,
                        "mock_test": True,
                        "observation": f"{rule_code} evaluated",
                    }
                    if status == "triggered"
                    else {}
                ),
            }

    return MockRule


def create_rule_services(statuses):
    return [
        create_mock_rule(
            rule["code"],
            rule["weight"],
            statuses[rule["code"]],
        )
        for rule in RULES
    ]


def run_pipeline(statuses):
    feature_snapshot = {
        "customer_id": CUSTOMER_ID,
        "as_of": AS_OF,
    }

    rule_services = create_rule_services(statuses)

    evaluation_result = evaluate_rules(
        db=None,
        customer_id=CUSTOMER_ID,
        feature_snapshot=feature_snapshot,
        as_of=AS_OF,
        rule_services=rule_services,
    )

    risk_result = RiskScoreAggregationService.aggregate(
        evaluation_result
    )

    return evaluation_result, risk_result


def run_tests():
    print("STARTING RISK SCORING PIPELINE TEST")
    print("=" * 65)

    print("\nTEST 1: COMPLETE RULE EVALUATION")
    statuses = {
        rule["code"]: "not_triggered"
        for rule in RULES
    }

    evaluation, risk = run_pipeline(statuses)

    assert evaluation["total_rules"] == 5
    assert len(evaluation["rule_results"]) == 5
    assert risk["total_rules"] == 5
    assert risk["risk_score"] == 0
    print("All five rules evaluated and aggregated.")
    print(f"Risk score: {risk['risk_score']}")
    print(f"Risk category: {risk['risk_category']}")

    print("\nTEST 2: MULTIPLE TRIGGERED RULES")
    statuses = {
        "TRANSACTION_SPIKE": "triggered",
        "REPEATED_FAILED_LOGINS": "triggered",
        "NEW_DEVICE_ACTIVITY": "not_triggered",
        "UNUSUAL_TRANSACTION_AMOUNT": "triggered",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN": "not_triggered",
    }

    evaluation, risk = run_pipeline(statuses)

    assert risk["risk_score"] == 70
    assert risk["risk_category"] == "High"
    assert len(risk["triggered_rules"]) == 3
    assert len(risk["reason_codes"]) == 3
    print("Triggered rules correctly contributed to the final score.")
    print(f"Risk score: {risk['risk_score']}")
    print(f"Risk category: {risk['risk_category']}")

    print("\nTEST 3: ALL RULES TRIGGERED")
    statuses = {
        rule["code"]: "triggered"
        for rule in RULES
    }

    evaluation, risk = run_pipeline(statuses)

    assert risk["risk_score"] == 100
    assert risk["risk_category"] == "Critical"
    assert len(risk["triggered_rules"]) == 5
    print("All five rules produced the maximum risk score.")

    print("\nTEST 4: INSUFFICIENT EVIDENCE")
    statuses = {
        "TRANSACTION_SPIKE": "triggered",
        "REPEATED_FAILED_LOGINS": "insufficient_evidence",
        "NEW_DEVICE_ACTIVITY": "not_triggered",
        "UNUSUAL_TRANSACTION_AMOUNT": "insufficient_evidence",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN": "not_triggered",
    }

    evaluation, risk = run_pipeline(statuses)

    assert risk["risk_score"] == 25
    assert len(risk["insufficient_evidence_rules"]) == 2
    assert risk["risk_category"] == "Low"
    print("Insufficient evidence was preserved without adding points.")

    print("\nTEST 5: RULE EVIDENCE PRESERVATION")
    statuses = {
        rule["code"]: "triggered"
        for rule in RULES
    }

    evaluation, risk = run_pipeline(statuses)

    for rule in RULES:
        rule_code = rule["code"]

        assert rule_code in risk["evidence"]
        assert risk["evidence"][rule_code]["status"] == "triggered"
        assert risk["evidence"][rule_code]["weight"] == rule["weight"]
        assert risk["evidence"][rule_code]["details"]["mock_test"] is True

    print("Evidence from all five rules was preserved.")

    print("\nTEST 6: CUSTOMER AND AS_OF CONSISTENCY")
    assert evaluation["customer_id"] == CUSTOMER_ID
    assert evaluation["as_of"] == AS_OF
    assert risk["customer_id"] == CUSTOMER_ID
    assert risk["as_of"] == AS_OF
    print("Customer ID and as_of remained consistent.")

    print("\nTEST 7: METHOD VERSION")
    assert evaluation["method_version"] == "rules_v1.0"
    assert risk["method_version"] == "rules_v1.0"
    print("Method version remained consistent.")

    print("\nTEST 8: INSUFFICIENT EVIDENCE DOES NOT NORMALIZE SCORE")
    statuses = {
        "TRANSACTION_SPIKE": "triggered",
        "REPEATED_FAILED_LOGINS": "insufficient_evidence",
        "NEW_DEVICE_ACTIVITY": "insufficient_evidence",
        "UNUSUAL_TRANSACTION_AMOUNT": "insufficient_evidence",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN": "insufficient_evidence",
    }

    evaluation, risk = run_pipeline(statuses)

    assert risk["risk_score"] == 25
    assert risk["risk_category"] == "Low"
    print("Risk score remained 25 without weight normalization.")

    print("\nALL RISK SCORING PIPELINE TESTS PASSED")


if __name__ == "__main__":
    run_tests()

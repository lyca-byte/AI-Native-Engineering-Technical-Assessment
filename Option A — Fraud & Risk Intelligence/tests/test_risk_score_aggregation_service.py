
from copy import deepcopy
from datetime import datetime, timezone

from app.risk_scoring.risk_score_aggregation_service import (
    RiskScoreAggregationService,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, tzinfo=timezone.utc
)

RULE_WEIGHTS = {
    "TRANSACTION_SPIKE": 25,
    "REPEATED_FAILED_LOGINS": 25,
    "NEW_DEVICE_ACTIVITY": 15,
    "UNUSUAL_TRANSACTION_AMOUNT": 20,
    "SUSPICIOUS_SHARED_DEVICE_PATTERN": 15,
}


def create_rule_result(rule_code, status):
    weight = RULE_WEIGHTS[rule_code]

    return {
        "rule_code": rule_code,
        "status": status,
        "weight": weight,
        "reason_code": (
            rule_code if status == "triggered" else None
        ),
        "as_of": AS_OF,
        "evidence": (
            {"test_evidence": "verified"}
            if status == "triggered"
            else {}
        ),
    }


def create_evaluation_result(statuses=None):
    if statuses is None:
        statuses = {
            rule_code: "not_triggered"
            for rule_code in RULE_WEIGHTS
        }

    rule_results = [
        create_rule_result(rule_code, statuses[rule_code])
        for rule_code in RULE_WEIGHTS
    ]

    return {
        "customer_id": "CUST_TEST_001",
        "as_of": AS_OF,
        "method_version": "rules_v1.0",
        "rule_results": rule_results,
        "total_rules": len(rule_results),
    }


def run_tests():
    print("STARTING RISK SCORE AGGREGATION TEST")
    print("=" * 65)

    print("\nTEST 1: ALL RULES NOT TRIGGERED")
    evaluation = create_evaluation_result()

    result = RiskScoreAggregationService.aggregate(evaluation)

    assert result["risk_score"] == 0
    assert result["risk_category"] == "Low"
    assert result["triggered_rules"] == []
    print("No triggered rules produced a score of zero.")

    print("\nTEST 2: ONE RULE TRIGGERED")
    statuses = {
        rule_code: "not_triggered"
        for rule_code in RULE_WEIGHTS
    }
    statuses["TRANSACTION_SPIKE"] = "triggered"

    result = RiskScoreAggregationService.aggregate(
        create_evaluation_result(statuses)
    )

    assert result["risk_score"] == 25
    assert result["risk_category"] == "Low"
    assert result["reason_codes"] == ["TRANSACTION_SPIKE"]
    print("One triggered rule correctly produced 25 points.")

    print("\nTEST 3: MULTIPLE RULES TRIGGERED")
    statuses = {
        "TRANSACTION_SPIKE": "triggered",
        "REPEATED_FAILED_LOGINS": "not_triggered",
        "NEW_DEVICE_ACTIVITY": "triggered",
        "UNUSUAL_TRANSACTION_AMOUNT": "triggered",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN": "not_triggered",
    }

    result = RiskScoreAggregationService.aggregate(
        create_evaluation_result(statuses)
    )

    assert result["risk_score"] == 60
    assert result["risk_category"] == "High"
    assert len(result["triggered_rules"]) == 3
    print("Three triggered rules correctly produced 60 points.")

    print("\nTEST 4: ALL RULES TRIGGERED")
    statuses = {
        rule_code: "triggered"
        for rule_code in RULE_WEIGHTS
    }

    result = RiskScoreAggregationService.aggregate(
        create_evaluation_result(statuses)
    )

    assert result["risk_score"] == 100
    assert result["risk_category"] == "Critical"
    assert len(result["triggered_rules"]) == 5
    print("All five triggered rules correctly produced 100 points.")

    print("\nTEST 5: INSUFFICIENT EVIDENCE")
    statuses = {
        "TRANSACTION_SPIKE": "triggered",
        "REPEATED_FAILED_LOGINS": "insufficient_evidence",
        "NEW_DEVICE_ACTIVITY": "not_triggered",
        "UNUSUAL_TRANSACTION_AMOUNT": "insufficient_evidence",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN": "not_triggered",
    }

    result = RiskScoreAggregationService.aggregate(
        create_evaluation_result(statuses)
    )

    assert result["risk_score"] == 25
    assert result["risk_category"] == "Low"
    assert len(result["insufficient_evidence_rules"]) == 2
    print("Insufficient evidence did not contribute points.")
    print("Insufficient evidence rules were preserved.")

    print("\nTEST 6: NO WEIGHT NORMALIZATION")
    statuses = {
        "TRANSACTION_SPIKE": "triggered",
        "REPEATED_FAILED_LOGINS": "not_triggered",
        "NEW_DEVICE_ACTIVITY": "insufficient_evidence",
        "UNUSUAL_TRANSACTION_AMOUNT": "insufficient_evidence",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN": "insufficient_evidence",
    }

    result = RiskScoreAggregationService.aggregate(
        create_evaluation_result(statuses)
    )

    assert result["risk_score"] == 25
    print("Score remained 25 without weight normalization.")

    print("\nTEST 7: RISK CATEGORY BOUNDARIES")
    expected_categories = {
        0: "Low",
        29: "Low",
        30: "Medium",
        59: "Medium",
        60: "High",
        79: "High",
        80: "Critical",
        100: "Critical",
    }

    for score, expected_category in expected_categories.items():
        actual_category = (
            RiskScoreAggregationService.determine_risk_category(
                score
            )
        )
        assert actual_category == expected_category

    print("All risk category boundaries verified.")

    print("\nTEST 8: MISSING RULE RESULT")
    evaluation = create_evaluation_result()
    evaluation["rule_results"].pop()
    evaluation["total_rules"] = 4

    try:
        RiskScoreAggregationService.aggregate(evaluation)
        raise AssertionError("Expected missing rule error.")
    except ValueError as error:
        assert "Exactly 5 rule results" in str(error)

    print("Missing rule result correctly rejected.")

    print("\nTEST 9: DUPLICATE RULE RESULT")
    evaluation = create_evaluation_result()
    evaluation["rule_results"][1] = deepcopy(
        evaluation["rule_results"][0]
    )

    try:
        RiskScoreAggregationService.aggregate(evaluation)
        raise AssertionError("Expected duplicate rule error.")
    except ValueError as error:
        assert "Duplicate rule result" in str(error)

    print("Duplicate rule result correctly rejected.")

    print("\nTEST 10: INVALID RULE WEIGHT")
    evaluation = create_evaluation_result()
    evaluation["rule_results"][0]["weight"] = 99

    try:
        RiskScoreAggregationService.aggregate(evaluation)
        raise AssertionError("Expected invalid weight error.")
    except ValueError as error:
        assert "Invalid weight" in str(error)

    print("Invalid rule weight correctly rejected.")

    print("\nTEST 11: AS_OF CONSISTENCY")
    evaluation = create_evaluation_result()
    evaluation["rule_results"][0]["as_of"] = datetime(
        2026, 10, 30, 17, 0, tzinfo=timezone.utc
    )

    try:
        RiskScoreAggregationService.aggregate(evaluation)
        raise AssertionError("Expected as_of mismatch error.")
    except ValueError as error:
        assert "as_of mismatch" in str(error)

    print("Rule as_of mismatch correctly rejected.")

    print("\nTEST 12: NAIVE AS_OF")
    evaluation = create_evaluation_result()
    evaluation["as_of"] = datetime(2026, 10, 31, 17, 0)

    try:
        RiskScoreAggregationService.aggregate(evaluation)
        raise AssertionError("Expected naive as_of error.")
    except ValueError as error:
        assert "timezone-aware" in str(error)

    print("Naive as_of correctly rejected.")

    print("\nTEST 13: REASON CODE VALIDATION")
    evaluation = create_evaluation_result()
    evaluation["rule_results"][0]["status"] = "triggered"
    evaluation["rule_results"][0]["reason_code"] = None

    try:
        RiskScoreAggregationService.aggregate(evaluation)
        raise AssertionError("Expected reason code error.")
    except ValueError as error:
        assert "reason_code" in str(error)

    print("Missing triggered reason code correctly rejected.")

    print("\nTEST 14: EVIDENCE PRESERVATION")
    statuses = {
        "TRANSACTION_SPIKE": "triggered",
        "REPEATED_FAILED_LOGINS": "not_triggered",
        "NEW_DEVICE_ACTIVITY": "not_triggered",
        "UNUSUAL_TRANSACTION_AMOUNT": "not_triggered",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN": "not_triggered",
    }

    result = RiskScoreAggregationService.aggregate(
        create_evaluation_result(statuses)
    )

    assert result["evidence"]["TRANSACTION_SPIKE"]["status"] == "triggered"
    assert result["evidence"]["TRANSACTION_SPIKE"]["weight"] == 25
    assert result["evidence"]["TRANSACTION_SPIKE"]["details"] == {
        "test_evidence": "verified"
    }
    assert result["is_probability"] is False
    print("Rule evidence and risk score interpretation preserved.")

    print("\nTEST 15: METHOD VERSION")
    result = RiskScoreAggregationService.aggregate(
        create_evaluation_result()
    )

    assert result["method_version"] == "rules_v1.0"
    assert result["total_rules"] == 5
    print("Method version and rule count verified.")

    print("\nALL RISK SCORE AGGREGATION TESTS PASSED")


if __name__ == "__main__":
    run_tests()

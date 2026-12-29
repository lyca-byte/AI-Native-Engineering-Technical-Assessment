from datetime import datetime, timezone

from app.risk_scoring.rule_evaluation_service import (
    RULE_DEFINITIONS,
)


class RiskScoreAggregationService:
    METHOD_VERSION = "rules_v1.0"

    EXPECTED_RULES = (
        "TRANSACTION_SPIKE",
        "REPEATED_FAILED_LOGINS",
        "NEW_DEVICE_ACTIVITY",
        "UNUSUAL_TRANSACTION_AMOUNT",
        "SUSPICIOUS_SHARED_DEVICE_PATTERN",
    )

    VALID_STATUSES = {
        "triggered",
        "not_triggered",
        "insufficient_evidence",
    }

    @classmethod
    def normalize_as_of(cls, as_of: datetime) -> datetime:
        if not isinstance(as_of, datetime):
            raise ValueError("as_of must be a datetime.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware.")

        return as_of.astimezone(timezone.utc)

    @classmethod
    def determine_risk_category(cls, risk_score: int) -> str:
        if not isinstance(risk_score, int) or isinstance(risk_score, bool):
            raise ValueError("risk_score must be an integer.")

        if not 0 <= risk_score <= 100:
            raise ValueError("risk_score must be between 0 and 100.")

        if risk_score <= 29:
            return "Low"

        if risk_score <= 59:
            return "Medium"

        if risk_score <= 79:
            return "High"

        return "Critical"

    @classmethod
    def validate_evaluation_result(
        cls,
        evaluation_result: dict,
    ) -> datetime:
        if not isinstance(evaluation_result, dict):
            raise ValueError("evaluation_result must be a dictionary.")

        required_fields = {
            "customer_id",
            "as_of",
            "method_version",
            "rule_results",
            "total_rules",
        }

        missing_fields = required_fields - evaluation_result.keys()

        if missing_fields:
            raise ValueError(
                f"Missing evaluation fields: {sorted(missing_fields)}"
            )

        if not isinstance(evaluation_result["customer_id"], str):
            raise ValueError("customer_id must be a string.")

        if not evaluation_result["customer_id"].strip():
            raise ValueError("customer_id cannot be empty.")

        if evaluation_result["method_version"] != cls.METHOD_VERSION:
            raise ValueError("Unsupported risk scoring method version.")

        as_of = cls.normalize_as_of(evaluation_result["as_of"])

        rule_results = evaluation_result["rule_results"]

        if not isinstance(rule_results, list):
            raise ValueError("rule_results must be a list.")

        if evaluation_result["total_rules"] != len(rule_results):
            raise ValueError("total_rules does not match rule_results length.")

        if len(rule_results) != len(cls.EXPECTED_RULES):
            raise ValueError(
                f"Exactly {len(cls.EXPECTED_RULES)} rule results are required."
            )

        observed_rules = []

        for result in rule_results:
            if not isinstance(result, dict):
                raise ValueError("Each rule result must be a dictionary.")

            required_rule_fields = {
                "rule_code",
                "status",
                "weight",
                "reason_code",
                "as_of",
                "evidence",
            }

            missing_rule_fields = (
                required_rule_fields - result.keys()
            )

            if missing_rule_fields:
                raise ValueError(
                    "Missing rule result fields: "
                    f"{sorted(missing_rule_fields)}"
                )

            rule_code = result["rule_code"]

            if rule_code not in cls.EXPECTED_RULES:
                raise ValueError(f"Unknown rule code: {rule_code}")

            if rule_code in observed_rules:
                raise ValueError(f"Duplicate rule result: {rule_code}")

            observed_rules.append(rule_code)

            if result["status"] not in cls.VALID_STATUSES:
                raise ValueError(
                    f"Invalid status for rule {rule_code}."
                )

            rule_definition = RULE_DEFINITIONS[rule_code]

            if isinstance(rule_definition, dict):
                expected_weight = rule_definition["weight"]
            else:
                expected_weight = rule_definition

            if result["weight"] != expected_weight:
                raise ValueError(
                    f"Invalid weight for rule {rule_code}: "
                    f"expected {expected_weight}."
                )

            rule_as_of = cls.normalize_as_of(result["as_of"])

            if rule_as_of != as_of:
                raise ValueError(
                    f"as_of mismatch for rule {rule_code}."
                )

            if not isinstance(result["evidence"], dict):
                raise ValueError(
                    f"Evidence for rule {rule_code} must be a dictionary."
                )

            if result["status"] == "triggered":
                if result["reason_code"] != rule_code:
                    raise ValueError(
                        f"Invalid reason_code for triggered rule {rule_code}."
                    )

                if not result["evidence"]:
                    raise ValueError(
                        f"Triggered rule {rule_code} must contain evidence."
                    )

            elif result["reason_code"] is not None:
                raise ValueError(
                    f"Non-triggered rule {rule_code} "
                    "must not contain a reason_code."
                )

        if set(observed_rules) != set(cls.EXPECTED_RULES):
            missing_rules = (
                set(cls.EXPECTED_RULES) - set(observed_rules)
            )
            raise ValueError(
                f"Missing rule results: {sorted(missing_rules)}"
            )

        return as_of

    @classmethod
    def aggregate(cls, evaluation_result: dict) -> dict:
        as_of = cls.validate_evaluation_result(evaluation_result)

        customer_id = evaluation_result["customer_id"]
        rule_results = evaluation_result["rule_results"]

        risk_score = 0
        triggered_rules = []
        insufficient_evidence_rules = []
        reason_codes = []
        evidence = {}

        for result in rule_results:
            rule_code = result["rule_code"]
            status = result["status"]

            if status == "triggered":
                risk_score += result["weight"]
                triggered_rules.append(rule_code)
                reason_codes.append(result["reason_code"])

            elif status == "insufficient_evidence":
                insufficient_evidence_rules.append(rule_code)

            evidence[rule_code] = {
                "status": status,
                "weight": result["weight"],
                "reason_code": result["reason_code"],
                "details": result["evidence"],
            }

        risk_score = min(100, risk_score)
        risk_category = cls.determine_risk_category(risk_score)

        return {
            "customer_id": customer_id,
            "as_of": as_of,
            "method_version": cls.METHOD_VERSION,
            "risk_score": risk_score,
            "risk_category": risk_category,
            "triggered_rules": triggered_rules,
            "reason_codes": reason_codes,
            "insufficient_evidence_rules": insufficient_evidence_rules,
            "total_rules": len(rule_results),
            "evidence": evidence,
            "is_probability": False,
        }

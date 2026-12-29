
from datetime import datetime, timezone

from sqlalchemy.orm import Session


RULE_DEFINITIONS = {
    "TRANSACTION_SPIKE": {"weight": 25},
    "REPEATED_FAILED_LOGINS": {"weight": 25},
    "NEW_DEVICE_ACTIVITY": {"weight": 15},
    "UNUSUAL_TRANSACTION_AMOUNT": {"weight": 20},
    "SUSPICIOUS_SHARED_DEVICE_PATTERN": {"weight": 15},
}

VALID_STATUSES = {
    "triggered",
    "not_triggered",
    "insufficient_evidence",
}


class RuleEvaluationService:
    """Coordinate and validate the evaluation results of all risk rules."""

    @staticmethod
    def normalize_as_of(as_of: datetime) -> datetime:
        if not isinstance(as_of, datetime):
            raise TypeError("as_of must be a datetime object.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware.")

        return as_of.astimezone(timezone.utc)

    @classmethod
    def validate_rule_result(
        cls,
        result: dict,
        expected_rule_code: str,
        as_of: datetime,
    ) -> dict:
        if not isinstance(result, dict):
            raise TypeError("Rule evaluation result must be a dictionary.")

        required_fields = {
            "rule_code",
            "status",
            "weight",
            "reason_code",
            "as_of",
            "evidence",
        }

        missing_fields = required_fields - set(result)

        if missing_fields:
            raise ValueError(
                "Rule result is missing fields: "
                + ", ".join(sorted(missing_fields))
            )

        if result["rule_code"] != expected_rule_code:
            raise ValueError(
                f"Unexpected rule code. Expected {expected_rule_code}, "
                f"received {result['rule_code']}."
            )

        status = result["status"]

        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid rule status: {status}")

        expected_weight = RULE_DEFINITIONS[expected_rule_code]["weight"]

        if (
            isinstance(result["weight"], bool)
            or not isinstance(result["weight"], int)
            or result["weight"] != expected_weight
        ):
            raise ValueError(
                f"Invalid weight for {expected_rule_code}. "
                f"Expected {expected_weight}."
            )

        if status == "triggered":
            if result["reason_code"] != expected_rule_code:
                raise ValueError(
                    "Triggered rules must use their rule code as reason_code."
                )
        elif result["reason_code"] is not None:
            raise ValueError(
                "Non-triggered rules must have reason_code set to None."
            )

        if not isinstance(result["evidence"], dict):
            raise TypeError("Rule evidence must be a dictionary.")

        if status == "triggered" and not result["evidence"]:
            raise ValueError(
                "Triggered rules must provide supporting evidence."
            )

        result_as_of = cls.normalize_as_of(result["as_of"])

        if result_as_of != as_of:
            raise ValueError(
                "Rule evaluation timestamp does not match the shared as_of."
            )

        return {
            "rule_code": expected_rule_code,
            "status": status,
            "weight": expected_weight,
            "reason_code": result["reason_code"],
            "as_of": as_of,
            "evidence": result["evidence"],
        }

    @classmethod
    def evaluate_rules(
        cls,
        db: Session,
        customer_id: str,
        feature_snapshot: dict,
        as_of: datetime,
        rule_services: list,
    ) -> dict:
        if not customer_id:
            raise ValueError("customer_id is required.")

        if not isinstance(feature_snapshot, dict):
            raise TypeError("feature_snapshot must be a dictionary.")

        normalized_as_of = cls.normalize_as_of(as_of)

        if feature_snapshot.get("customer_id") != customer_id:
            raise ValueError(
                "Feature snapshot customer_id does not match "
                "the requested customer."
            )

        snapshot_as_of = cls.normalize_as_of(
            feature_snapshot.get("as_of")
        )

        if snapshot_as_of != normalized_as_of:
            raise ValueError(
                "Feature snapshot as_of does not match "
                "the evaluation as_of."
            )

        expected_rule_codes = list(RULE_DEFINITIONS)

        provided_rule_codes = [
            getattr(rule_service, "RULE_CODE", None)
            for rule_service in rule_services
        ]

        if len(provided_rule_codes) != len(expected_rule_codes):
            raise ValueError("Exactly five rule services must be provided.")

        if len(set(provided_rule_codes)) != len(provided_rule_codes):
            raise ValueError("Duplicate rule services are not allowed.")

        if set(provided_rule_codes) != set(expected_rule_codes):
            raise ValueError(
                "The provided rule services do not match "
                "the five required rules."
            )

        services_by_code = {
            rule_service.RULE_CODE: rule_service
            for rule_service in rule_services
        }

        rule_results = []

        for rule_code in expected_rule_codes:
            rule_service = services_by_code[rule_code]

            result = rule_service.evaluate(
                db=db,
                customer_id=customer_id,
                feature_snapshot=feature_snapshot,
                as_of=normalized_as_of,
            )

            validated_result = cls.validate_rule_result(
                result=result,
                expected_rule_code=rule_code,
                as_of=normalized_as_of,
            )

            rule_results.append(validated_result)

        return {
            "customer_id": customer_id,
            "as_of": normalized_as_of,
            "method_version": "rules_v1.0",
            "rule_results": rule_results,
            "total_rules": len(rule_results),
        }


def evaluate_rules(
    db: Session,
    customer_id: str,
    feature_snapshot: dict,
    as_of: datetime,
    rule_services: list,
) -> dict:
    """Module-level interface for evaluating all five risk rules."""
    return RuleEvaluationService.evaluate_rules(
        db=db,
        customer_id=customer_id,
        feature_snapshot=feature_snapshot,
        as_of=as_of,
        rule_services=rule_services,
    )

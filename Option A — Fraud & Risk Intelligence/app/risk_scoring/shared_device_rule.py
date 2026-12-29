
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
)
from app.models import CustomerProfile, LoginEvent, Transaction

from app.risk_scoring.transaction_spike_rule import TransactionSpikeRule
from app.risk_scoring.failed_login_rule import FailedLoginRule
from app.risk_scoring.new_device_rule import NewDeviceRule
from app.risk_scoring.unusual_transaction_amount_rule import (
    UnusualTransactionAmountRule,
)


class SharedDeviceRule:
    RULE_CODE = "SUSPICIOUS_SHARED_DEVICE_PATTERN"
    WEIGHT = 15
    MIN_OTHER_CUSTOMERS = 3

    BEHAVIOR_RULES = (
        TransactionSpikeRule,
        FailedLoginRule,
        NewDeviceRule,
        UnusualTransactionAmountRule,
    )

    @staticmethod
    def normalize_as_of(as_of: datetime) -> datetime:
        if not isinstance(as_of, datetime):
            raise ValueError("as_of must be a datetime.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware.")

        return as_of.astimezone(timezone.utc)

    @staticmethod
    def normalize_database_datetime(value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def create_window(cls, as_of: datetime) -> dict:
        window_end = cls.normalize_as_of(as_of)
        window_start = window_end - timedelta(days=30)

        return {
            "start": window_start,
            "end": window_end,
            "interval": "[start, end)",
            "duration_days": 30,
        }

    @classmethod
    def create_result(
        cls,
        status: str,
        as_of: datetime,
        evidence: dict,
    ) -> dict:
        return {
            "rule_code": cls.RULE_CODE,
            "status": status,
            "weight": cls.WEIGHT,
            "reason_code": cls.RULE_CODE if status == "triggered" else None,
            "as_of": cls.normalize_as_of(as_of),
            "evidence": evidence,
        }

    @classmethod
    def validate_feature_snapshot(
        cls,
        customer_id: str,
        feature_snapshot: dict,
        as_of: datetime,
    ) -> None:
        if not isinstance(feature_snapshot, dict):
            raise ValueError("feature_snapshot must be a dictionary.")

        if feature_snapshot.get("customer_id") != customer_id:
            raise ValueError("Feature snapshot customer_id mismatch.")

        snapshot_as_of = feature_snapshot.get("as_of")

        if not isinstance(snapshot_as_of, datetime):
            raise ValueError("Feature snapshot as_of must be a datetime.")

        if snapshot_as_of.tzinfo is None or snapshot_as_of.utcoffset() is None:
            raise ValueError("Feature snapshot as_of must be timezone-aware.")

        if cls.normalize_as_of(snapshot_as_of) != cls.normalize_as_of(as_of):
            raise ValueError("Feature snapshot as_of mismatch.")

    @classmethod
    def evaluate_behavior_rules(
        cls,
        db: Session,
        customer_id: str,
        feature_snapshot: dict,
        as_of: datetime,
    ) -> list[dict]:
        results = []

        for rule_service in cls.BEHAVIOR_RULES:
            result = rule_service.evaluate(
                db=db,
                customer_id=customer_id,
                feature_snapshot=feature_snapshot,
                as_of=as_of,
            )
            results.append(result)

        return results

    @classmethod
    def get_customer_device_ids(
        cls,
        db: Session,
        customer_id: str,
        window_start: datetime,
        window_end: datetime,
    ) -> set[str]:
        login_device_ids = db.scalars(
            select(LoginEvent.device_id).where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
                LoginEvent.login_status.in_(["Success", "Failed"]),
            )
        ).all()

        transaction_device_ids = db.scalars(
            select(Transaction.device_id).where(
                Transaction.customer_id == customer_id,
                Transaction.transaction_timestamp >= window_start,
                Transaction.transaction_timestamp < window_end,
                Transaction.transaction_status.in_(
                    ["Success", "Failed", "Pending"]
                ),
            )
        ).all()

        return set(login_device_ids) | set(transaction_device_ids)

    @classmethod
    def get_other_customers_for_device(
        cls,
        db: Session,
        device_id: str,
        customer_id: str,
        window_start: datetime,
        window_end: datetime,
    ) -> set[str]:
        login_customer_ids = db.scalars(
            select(LoginEvent.customer_id).where(
                LoginEvent.device_id == device_id,
                LoginEvent.customer_id != customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
                LoginEvent.login_status.in_(["Success", "Failed"]),
            )
        ).all()

        transaction_customer_ids = db.scalars(
            select(Transaction.customer_id).where(
                Transaction.device_id == device_id,
                Transaction.customer_id != customer_id,
                Transaction.transaction_timestamp >= window_start,
                Transaction.transaction_timestamp < window_end,
                Transaction.transaction_status.in_(
                    ["Success", "Failed", "Pending"]
                ),
            )
        ).all()

        return set(login_customer_ids) | set(transaction_customer_ids)

    @classmethod
    def evaluate(
        cls,
        db: Session,
        customer_id: str,
        feature_snapshot: dict,
        as_of: datetime,
    ) -> dict:
        normalized_as_of = cls.normalize_as_of(as_of)
        cls.validate_feature_snapshot(
            customer_id,
            feature_snapshot,
            normalized_as_of,
        )

        window = cls.create_window(normalized_as_of)
        window_start = window["start"]
        window_end = window["end"]

        evidence = {
            "window": {
                "start": window_start.isoformat(),
                "end": window_end.isoformat(),
                "interval": window["interval"],
                "duration_days": window["duration_days"],
            },
            "minimum_other_customers": cls.MIN_OTHER_CUSTOMERS,
            "weight": cls.WEIGHT,
        }

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(f"Unknown customer_id: {customer_id}")

        registration_date = cls.normalize_database_datetime(
            customer.registration_date
        )

        if window_start < ACTIVITY_START_UTC:
            evidence["insufficient_reason"] = (
                "The 30-day activity window is not fully covered."
            )
            return cls.create_result(
                "insufficient_evidence",
                normalized_as_of,
                evidence,
            )

        if registration_date > window_start:
            evidence["insufficient_reason"] = (
                "Customer registration started after the observation window."
            )
            return cls.create_result(
                "insufficient_evidence",
                normalized_as_of,
                evidence,
            )

        behavior_results = cls.evaluate_behavior_rules(
            db,
            customer_id,
            feature_snapshot,
            normalized_as_of,
        )

        triggered_behavior_rules = [
            result["rule_code"]
            for result in behavior_results
            if result.get("status") == "triggered"
        ]

        insufficient_behavior_rules = [
            result["rule_code"]
            for result in behavior_results
            if result.get("status") == "insufficient_evidence"
        ]

        evidence["behavior_indicators"] = {
            result["rule_code"]: result["status"]
            for result in behavior_results
        }
        evidence["triggered_behavior_rules"] = triggered_behavior_rules

        if not triggered_behavior_rules:
            if insufficient_behavior_rules:
                evidence["insufficient_behavior_rules"] = (
                    insufficient_behavior_rules
                )
                evidence["insufficient_reason"] = (
                    "Previous behavior rules do not have sufficient evidence."
                )
                return cls.create_result(
                    "insufficient_evidence",
                    normalized_as_of,
                    evidence,
                )

            evidence["shared_devices"] = []
            evidence["triggered"] = False

            return cls.create_result(
                "not_triggered",
                normalized_as_of,
                evidence,
            )

        customer_device_ids = cls.get_customer_device_ids(
            db,
            customer_id,
            window_start,
            window_end,
        )

        shared_devices = []

        for device_id in sorted(customer_device_ids):
            other_customer_ids = cls.get_other_customers_for_device(
                db,
                device_id,
                customer_id,
                window_start,
                window_end,
            )

            other_customer_count = len(other_customer_ids)

            if other_customer_count >= cls.MIN_OTHER_CUSTOMERS:
                shared_devices.append(
                    {
                        "device_id": device_id,
                        "other_customer_count": other_customer_count,
                        "minimum_other_customers": cls.MIN_OTHER_CUSTOMERS,
                    }
                )

        evidence["customer_device_count"] = len(customer_device_ids)
        evidence["shared_devices"] = shared_devices
        evidence["triggered"] = bool(shared_devices)

        if shared_devices:
            evidence["trigger_condition"] = (
                "At least one device was used by the customer and "
                "at least three other distinct customers within 30 days, "
                "with at least one triggered behavior indicator."
            )

            return cls.create_result(
                "triggered",
                normalized_as_of,
                evidence,
            )

        return cls.create_result(
            "not_triggered",
            normalized_as_of,
            evidence,
        )

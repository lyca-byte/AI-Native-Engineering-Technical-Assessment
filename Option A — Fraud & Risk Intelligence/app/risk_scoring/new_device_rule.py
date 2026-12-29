
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
    ACTIVITY_END_UTC,
)
from app.models import CustomerProfile


class NewDeviceRule:
    """Evaluate whether a customer used a new device in the last 7 days."""

    RULE_CODE = "NEW_DEVICE_ACTIVITY"
    WEIGHT = 15

    WINDOW_DAYS = 7
    MINIMUM_NEW_DEVICES = 1

    FEATURE_NAME = "new_device_count_7d"

    VALID_FEATURE_STATUSES = {
        "complete",
        "no_activity",
    }

    @staticmethod
    def normalize_as_of(as_of: datetime) -> datetime:
        if not isinstance(as_of, datetime):
            raise TypeError("as_of must be a datetime object.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware.")

        return as_of.astimezone(timezone.utc)

    @staticmethod
    def normalize_database_datetime(value: datetime) -> datetime:
        """Interpret naive SQLite timestamps as UTC."""
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def create_window(cls, as_of: datetime) -> dict:
        normalized_as_of = cls.normalize_as_of(as_of)
        window_end = normalized_as_of
        window_start = window_end - timedelta(days=cls.WINDOW_DAYS)

        return {
            "start": window_start,
            "end": window_end,
            "interval": "[as_of - 7 days, as_of)",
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
            "reason_code": (
                cls.RULE_CODE if status == "triggered" else None
            ),
            "as_of": as_of,
            "evidence": evidence,
        }

    @classmethod
    def evaluate(
        cls,
        db: Session,
        customer_id: str,
        feature_snapshot: dict,
        as_of: datetime,
    ) -> dict:
        if not customer_id:
            raise ValueError("customer_id is required.")

        if not isinstance(feature_snapshot, dict):
            raise TypeError("feature_snapshot must be a dictionary.")

        normalized_as_of = cls.normalize_as_of(as_of)

        if feature_snapshot.get("customer_id") != customer_id:
            raise ValueError(
                "Feature snapshot customer_id does not match."
            )

        snapshot_as_of = cls.normalize_as_of(
            feature_snapshot.get("as_of")
        )

        if snapshot_as_of != normalized_as_of:
            raise ValueError(
                "Feature snapshot as_of does not match evaluation as_of."
            )

        features = feature_snapshot.get("features")
        feature_status = feature_snapshot.get("feature_status")

        if not isinstance(features, dict):
            raise ValueError(
                "Feature snapshot features must be a dictionary."
            )

        if not isinstance(feature_status, dict):
            raise ValueError(
                "Feature snapshot feature_status must be a dictionary."
            )

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(f"Customer not found: {customer_id}")

        window = cls.create_window(normalized_as_of)

        if (
            window["start"] < ACTIVITY_START_UTC
            or normalized_as_of > ACTIVITY_END_UTC
        ):
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": (
                        "The 7-day observation window is not fully "
                        "covered by the dataset."
                    ),
                    "window_start": window["start"],
                    "window_end": window["end"],
                    "available_history_start": ACTIVITY_START_UTC,
                    "available_history_end": ACTIVITY_END_UTC,
                    "window": window["interval"],
                    "weight": cls.WEIGHT,
                },
            )

        registration_date = cls.normalize_database_datetime(
            customer.registration_date
        )

        if registration_date > normalized_as_of:
            raise ValueError(
                "Customer registration date cannot be after as_of."
            )

        feature_value = features.get(cls.FEATURE_NAME)
        feature_status_value = feature_status.get(cls.FEATURE_NAME)

        if feature_status_value not in cls.VALID_FEATURE_STATUSES:
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": (
                        "Customer history is insufficient to determine "
                        "new device activity."
                    ),
                    "feature_status": feature_status_value,
                    "feature_value": feature_value,
                    "feature_name": cls.FEATURE_NAME,
                    "window": window["interval"],
                    "weight": cls.WEIGHT,
                },
            )

        if (
            isinstance(feature_value, bool)
            or not isinstance(feature_value, int)
            or feature_value < 0
        ):
            raise ValueError(
                "new_device_count_7d must be a non-negative integer."
            )

        triggered = feature_value >= cls.MINIMUM_NEW_DEVICES

        evidence = {
            "new_device_count_7d": feature_value,
            "feature_status": feature_status_value,
            "minimum_new_devices": cls.MINIMUM_NEW_DEVICES,
            "window_days": cls.WINDOW_DAYS,
            "window": {
                "start": window["start"],
                "end": window["end"],
                "interval": window["interval"],
            },
            "weight": cls.WEIGHT,
        }

        return cls.create_result(
            status="triggered" if triggered else "not_triggered",
            as_of=normalized_as_of,
            evidence=evidence,
        )

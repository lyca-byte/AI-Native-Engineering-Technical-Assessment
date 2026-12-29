
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
)
from app.models import CustomerProfile, LoginEvent


class FailedLoginRule:
    """Evaluate repeated failed login attempts within the last 24 hours."""

    RULE_CODE = "REPEATED_FAILED_LOGINS"
    WEIGHT = 25

    WINDOW_HOURS = 24
    MINIMUM_FAILED_LOGINS = 3

    FAILED_STATUS = "Failed"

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
        window_start = window_end - timedelta(hours=cls.WINDOW_HOURS)

        return {
            "start": window_start,
            "end": window_end,
            "interval": "[as_of - 24 hours, as_of)",
        }

    @staticmethod
    def count_failed_logins(
        db: Session,
        customer_id: str,
        window_start: datetime,
        window_end: datetime,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(LoginEvent)
            .where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
                LoginEvent.login_status == FailedLoginRule.FAILED_STATUS,
            )
        )

        return int(db.scalar(statement) or 0)

    @staticmethod
    def count_failed_logins_7d(
        db: Session,
        customer_id: str,
        as_of: datetime,
    ) -> int:
        window_start = as_of - timedelta(days=7)

        statement = (
            select(func.count())
            .select_from(LoginEvent)
            .where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < as_of,
                LoginEvent.login_status == FailedLoginRule.FAILED_STATUS,
            )
        )

        return int(db.scalar(statement) or 0)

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

        feature_name = "failed_login_count_7d"
        feature_value = features.get(feature_name)
        feature_status_value = feature_status.get(feature_name)

        valid_history_statuses = {
            "complete",
            "no_login_events",
        }

        if (
            feature_status_value not in valid_history_statuses
            or feature_value is None
        ):
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": "Recent login history is insufficient.",
                    "feature_status": feature_status_value,
                    "feature_value": feature_value,
                    "feature_window": "[as_of - 7 days, as_of)",
                    "weight": cls.WEIGHT,
                },
            )

        if (
            isinstance(feature_value, bool)
            or not isinstance(feature_value, int)
            or feature_value < 0
        ):
            raise ValueError(
                "failed_login_count_7d must be a non-negative integer."
            )

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(f"Customer not found: {customer_id}")

        window = cls.create_window(normalized_as_of)

        if window["start"] < ACTIVITY_START_UTC:
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": "The 24-hour window is not fully covered by the dataset.",
                    "window_start": window["start"],
                    "available_history_start": ACTIVITY_START_UTC,
                    "window": window["interval"],
                    "weight": cls.WEIGHT,
                },
            )

        registration_date = cls.normalize_database_datetime(
            customer.registration_date
        )

        if registration_date > window["start"]:
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": "Customer registration occurred after the observation window started.",
                    "registration_date": registration_date,
                    "window_start": window["start"],
                    "weight": cls.WEIGHT,
                },
            )

        database_count_7d = cls.count_failed_logins_7d(
            db=db,
            customer_id=customer_id,
            as_of=normalized_as_of,
        )

        if database_count_7d != feature_value:
            raise ValueError(
                "Failed login count does not match the persisted feature snapshot."
            )

        failed_login_count = cls.count_failed_logins(
            db=db,
            customer_id=customer_id,
            window_start=window["start"],
            window_end=window["end"],
        )

        triggered = (
            failed_login_count >= cls.MINIMUM_FAILED_LOGINS
        )

        evidence = {
            "failed_login_count_24h": failed_login_count,
            "minimum_failed_logins": cls.MINIMUM_FAILED_LOGINS,
            "window_hours": cls.WINDOW_HOURS,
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


from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
)
from app.models import CustomerProfile, Transaction


class TransactionSpikeRule:
    """Evaluate transaction spikes against a prior 30-day baseline."""

    RULE_CODE = "TRANSACTION_SPIKE"
    WEIGHT = 25

    RECENT_WINDOW_DAYS = 7
    BASELINE_WINDOW_DAYS = 30
    BASELINE_GAP_DAYS = 7

    MINIMUM_RECENT_TRANSACTIONS = 5
    SPIKE_MULTIPLIER = 2

    VALID_TRANSACTION_STATUSES = (
        "Success",
        "Failed",
        "Pending",
    )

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
    def create_windows(cls, as_of: datetime) -> dict:
        normalized_as_of = cls.normalize_as_of(as_of)

        recent_end = normalized_as_of
        recent_start = recent_end - timedelta(
            days=cls.RECENT_WINDOW_DAYS
        )

        baseline_end = recent_start
        baseline_start = baseline_end - timedelta(
            days=cls.BASELINE_WINDOW_DAYS
        )

        return {
            "recent": {
                "start": recent_start,
                "end": recent_end,
                "interval": "[as_of - 7 days, as_of)",
            },
            "baseline": {
                "start": baseline_start,
                "end": baseline_end,
                "interval": "[as_of - 37 days, as_of - 7 days)",
            },
        }

    @staticmethod
    def count_transactions(
        db: Session,
        customer_id: str,
        window_start: datetime,
        window_end: datetime,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(Transaction)
            .where(
                Transaction.customer_id == customer_id,
                Transaction.transaction_timestamp >= window_start,
                Transaction.transaction_timestamp < window_end,
                Transaction.transaction_status.in_(
                    TransactionSpikeRule.VALID_TRANSACTION_STATUSES
                ),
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
            raise ValueError("Feature snapshot features must be a dictionary.")

        if not isinstance(feature_status, dict):
            raise ValueError(
                "Feature snapshot feature_status must be a dictionary."
            )

        feature_name = "transaction_count_7d"
        recent_feature_status = feature_status.get(feature_name)
        recent_feature_value = features.get(feature_name)

        valid_history_statuses = {
            "complete",
            "no_transactions",
        }

        if (
            recent_feature_status not in valid_history_statuses
            or recent_feature_value is None
        ):
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": "Recent transaction history is insufficient.",
                    "feature_status": recent_feature_status,
                    "feature_value": recent_feature_value,
                    "window": "[as_of - 7 days, as_of)",
                    "weight": cls.WEIGHT,
                },
            )

        if (
            isinstance(recent_feature_value, bool)
            or not isinstance(recent_feature_value, int)
            or recent_feature_value < 0
        ):
            raise ValueError(
                "transaction_count_7d must be a non-negative integer."
            )

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(f"Customer not found: {customer_id}")

        windows = cls.create_windows(normalized_as_of)
        recent_window = windows["recent"]
        baseline_window = windows["baseline"]

        if baseline_window["start"] < ACTIVITY_START_UTC:
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": "Baseline history is not fully covered by the dataset.",
                    "baseline_window_start": baseline_window["start"],
                    "available_history_start": ACTIVITY_START_UTC,
                    "baseline_window": baseline_window["interval"],
                    "weight": cls.WEIGHT,
                },
            )

        registration_date = cls.normalize_database_datetime(
            customer.registration_date
        )

        if registration_date > baseline_window["start"]:
            return cls.create_result(
                status="insufficient_evidence",
                as_of=normalized_as_of,
                evidence={
                    "reason": "Customer registration occurred after the baseline window started.",
                    "registration_date": registration_date,
                    "baseline_window_start": baseline_window["start"],
                    "weight": cls.WEIGHT,
                },
            )

        baseline_count = cls.count_transactions(
            db=db,
            customer_id=customer_id,
            window_start=baseline_window["start"],
            window_end=baseline_window["end"],
        )

        recent_count = cls.count_transactions(
            db=db,
            customer_id=customer_id,
            window_start=recent_window["start"],
            window_end=recent_window["end"],
        )

        if recent_count != recent_feature_value:
            raise ValueError(
                "Recent transaction count does not match the persisted feature snapshot."
            )

        expected_count = (
            baseline_count / cls.BASELINE_WINDOW_DAYS
        ) * cls.RECENT_WINDOW_DAYS

        required_spike_count = (
            expected_count * cls.SPIKE_MULTIPLIER
        )

        triggered = (
            recent_count >= cls.MINIMUM_RECENT_TRANSACTIONS
            and recent_count >= required_spike_count
        )

        evidence = {
            "recent_transaction_count": recent_count,
            "baseline_transaction_count": baseline_count,
            "expected_transaction_count": expected_count,
            "minimum_recent_transactions": cls.MINIMUM_RECENT_TRANSACTIONS,
            "spike_multiplier": cls.SPIKE_MULTIPLIER,
            "required_spike_count": required_spike_count,
            "recent_window": {
                "start": recent_window["start"],
                "end": recent_window["end"],
                "interval": recent_window["interval"],
            },
            "baseline_window": {
                "start": baseline_window["start"],
                "end": baseline_window["end"],
                "interval": baseline_window["interval"],
            },
            "weight": cls.WEIGHT,
        }

        return cls.create_result(
            status="triggered" if triggered else "not_triggered",
            as_of=normalized_as_of,
            evidence=evidence,
        )

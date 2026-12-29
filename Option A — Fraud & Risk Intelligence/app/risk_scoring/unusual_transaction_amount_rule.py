
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
)
from app.models import CustomerProfile, Transaction


class UnusualTransactionAmountRule:
    """Evaluate unusually large transaction amounts over 30 days."""

    RULE_CODE = "UNUSUAL_TRANSACTION_AMOUNT"
    WEIGHT = 20

    WINDOW_DAYS = 30
    MINIMUM_TRANSACTIONS = 3
    AMOUNT_MULTIPLIER = Decimal("3")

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
    def create_window(cls, as_of: datetime) -> dict:
        normalized_as_of = cls.normalize_as_of(as_of)
        window_end = normalized_as_of
        window_start = window_end - timedelta(days=cls.WINDOW_DAYS)

        return {
            "start": window_start,
            "end": window_end,
            "interval": "[as_of - 30 days, as_of)",
        }

    @classmethod
    def get_transaction_statistics(
        cls,
        db: Session,
        customer_id: str,
        window_start: datetime,
        window_end: datetime,
    ) -> dict:
        base_conditions = (
            Transaction.customer_id == customer_id,
            Transaction.transaction_timestamp >= window_start,
            Transaction.transaction_timestamp < window_end,
            Transaction.transaction_status.in_(
                cls.VALID_TRANSACTION_STATUSES
            ),
        )

        count_statement = (
            select(func.count())
            .select_from(Transaction)
            .where(*base_conditions)
        )

        amount_statement = (
            select(
                func.count(Transaction.amount),
                func.avg(Transaction.amount),
                func.max(Transaction.amount),
            )
            .select_from(Transaction)
            .where(
                *base_conditions,
                Transaction.amount > 0,
            )
        )

        transaction_count = int(db.scalar(count_statement) or 0)
        amount_result = db.execute(amount_statement).one()

        positive_amount_count = int(amount_result[0] or 0)
        average_amount = amount_result[1]
        maximum_amount = amount_result[2]

        return {
            "transaction_count": transaction_count,
            "positive_amount_count": positive_amount_count,
            "average_amount": (
                Decimal(str(average_amount))
                if average_amount is not None
                else None
            ),
            "maximum_amount": (
                Decimal(str(maximum_amount))
                if maximum_amount is not None
                else None
            ),
        }

    @staticmethod
    def to_decimal(value, field_name: str):
        if isinstance(value, bool) or value is None:
            raise ValueError(
                f"{field_name} must be a valid numeric value."
            )

        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError(
                f"{field_name} must be a valid numeric value."
            )

        if not result.is_finite():
            raise ValueError(
                f"{field_name} must be finite."
            )

        return result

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

        count_feature = "transaction_count_30d"
        average_feature = "average_transaction_amount_30d"
        maximum_feature = "max_transaction_amount_30d"

        required_features = (
            count_feature,
            average_feature,
            maximum_feature,
        )

        valid_history_statuses = {
            "complete",
            "no_transactions",
        }

        for feature_name in required_features:
            status = feature_status.get(feature_name)
            value = features.get(feature_name)

            if (
                status not in valid_history_statuses
                or value is None
            ):
                return cls.create_result(
                    status="insufficient_evidence",
                    as_of=normalized_as_of,
                    evidence={
                        "reason": (
                            "Transaction history or amount statistics "
                            "are insufficient."
                        ),
                        "feature_name": feature_name,
                        "feature_status": status,
                        "feature_value": value,
                        "weight": cls.WEIGHT,
                    },
                )

        transaction_count_feature = features[count_feature]

        if (
            isinstance(transaction_count_feature, bool)
            or not isinstance(transaction_count_feature, int)
            or transaction_count_feature < 0
        ):
            raise ValueError(
                "transaction_count_30d must be a non-negative integer."
            )

        average_feature_value = cls.to_decimal(
            features[average_feature],
            average_feature,
        )

        maximum_feature_value = cls.to_decimal(
            features[maximum_feature],
            maximum_feature,
        )

        if average_feature_value < 0 or maximum_feature_value < 0:
            raise ValueError(
                "Transaction amount features cannot be negative."
            )

        if maximum_feature_value < average_feature_value:
            raise ValueError(
                "Maximum transaction amount cannot be below the average."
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
                    "reason": (
                        "The 30-day window is not fully covered "
                        "by the dataset."
                    ),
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
                    "reason": (
                        "Customer registration occurred after "
                        "the observation window started."
                    ),
                    "registration_date": registration_date,
                    "window_start": window["start"],
                    "weight": cls.WEIGHT,
                },
            )

        statistics = cls.get_transaction_statistics(
            db=db,
            customer_id=customer_id,
            window_start=window["start"],
            window_end=window["end"],
        )

        if statistics["transaction_count"] != transaction_count_feature:
            raise ValueError(
                "Transaction count does not match the persisted feature snapshot."
            )

        database_average = statistics["average_amount"]
        database_maximum = statistics["maximum_amount"]

        if database_average is None or database_maximum is None:
            if (
                average_feature_value != Decimal("0")
                or maximum_feature_value != Decimal("0")
            ):
                raise ValueError(
                    "Transaction amount features do not match database history."
                )

            if statistics["positive_amount_count"] != 0:
                raise ValueError(
                    "Transaction amount statistics are inconsistent."
                )
        else:
            if (
                abs(database_average - average_feature_value)
                > Decimal("0.01")
                or abs(database_maximum - maximum_feature_value)
                > Decimal("0.01")
            ):
                raise ValueError(
                    "Transaction amount statistics do not match the persisted feature snapshot."
                )

        if transaction_count_feature == 0:
            if (
                average_feature_value != Decimal("0")
                or maximum_feature_value != Decimal("0")
            ):
                raise ValueError(
                    "Empty transaction history must have zero amount features."
                )

        triggered = (
            transaction_count_feature >= cls.MINIMUM_TRANSACTIONS
            and database_average is not None
            and database_maximum is not None
            and database_average > 0
            and database_maximum
            > database_average * cls.AMOUNT_MULTIPLIER
        )

        evidence = {
            "transaction_count_30d": transaction_count_feature,
            "positive_amount_count_30d": (
                statistics["positive_amount_count"]
            ),
            "average_transaction_amount_30d": (
                str(database_average)
                if database_average is not None
                else "0"
            ),
            "maximum_transaction_amount_30d": (
                str(database_maximum)
                if database_maximum is not None
                else "0"
            ),
            "minimum_transactions": cls.MINIMUM_TRANSACTIONS,
            "amount_multiplier": str(cls.AMOUNT_MULTIPLIER),
            "required_maximum_amount": (
                str(database_average * cls.AMOUNT_MULTIPLIER)
                if database_average is not None
                else "0"
            ),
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

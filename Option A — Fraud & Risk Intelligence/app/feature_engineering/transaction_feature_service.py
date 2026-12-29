
from datetime import timezone

from sqlalchemy import func, select

from app.models import CustomerProfile, Transaction
from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
)


class TransactionFeatureService:
    """Calculate point-in-time transaction features for a customer."""

    @staticmethod
    def normalize_datetime(value):
        """Normalize a datetime value to UTC."""

        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def is_customer_history_complete(
        cls,
        customer,
        window,
    ):
        """Check dataset coverage and customer registration history."""

        dataset_coverage = (
            FeatureEngineeringService.check_history_coverage(window)
        )

        if not dataset_coverage["is_fully_covered"]:
            return False

        registration_date = cls.normalize_datetime(
            customer.registration_date
        )

        window_start = window["window_start"]

        return registration_date <= window_start

    @staticmethod
    def count_transactions(
        db,
        customer_id,
        window,
    ):
        """Count all transactions within the requested window."""

        statement = (
            select(func.count(Transaction.transaction_id))
            .where(
                Transaction.customer_id == customer_id,
                Transaction.transaction_timestamp
                >= window["window_start"],
                Transaction.transaction_timestamp
                < window["window_end"],
            )
        )

        return db.scalar(statement) or 0

    @staticmethod
    def calculate_amount_statistics(
        db,
        customer_id,
        window,
    ):
        """Calculate average and maximum positive transaction amounts."""

        statement = select(
            func.avg(Transaction.amount),
            func.max(Transaction.amount),
        ).where(
            Transaction.customer_id == customer_id,
            Transaction.transaction_timestamp
            >= window["window_start"],
            Transaction.transaction_timestamp
            < window["window_end"],
            Transaction.amount > 0,
        )

        average_amount, maximum_amount = db.execute(
            statement
        ).one()

        return {
            "average_transaction_amount_30d": (
                average_amount
            ),
            "max_transaction_amount_30d": (
                maximum_amount
            ),
        }

    @classmethod
    def calculate_features(
        cls,
        db,
        customer_id,
        context,
    ):
        """
        Calculate transaction features using an existing
        feature calculation context.
        """

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(
                f"Customer not found: {customer_id}"
            )

        window_7d = context["windows"]["7d"]
        window_30d = context["windows"]["30d"]

        features = {
            "transaction_count_7d": None,
            "transaction_count_30d": None,
            "average_transaction_amount_30d": None,
            "max_transaction_amount_30d": None,
        }

        feature_status = {}

        # 7-day transaction count.
        is_7d_complete = cls.is_customer_history_complete(
            customer,
            window_7d,
        )

        if is_7d_complete:
            features["transaction_count_7d"] = (
                cls.count_transactions(
                    db,
                    customer_id,
                    window_7d,
                )
            )
            feature_status["transaction_count_7d"] = "complete"
        else:
            feature_status["transaction_count_7d"] = (
                "insufficient_history"
            )

        # 30-day transaction count and amount statistics.
        is_30d_complete = cls.is_customer_history_complete(
            customer,
            window_30d,
        )

        if is_30d_complete:
            transaction_count_30d = cls.count_transactions(
                db,
                customer_id,
                window_30d,
            )

            features["transaction_count_30d"] = (
                transaction_count_30d
            )

            feature_status["transaction_count_30d"] = "complete"

            if transaction_count_30d > 0:
                amount_statistics = cls.calculate_amount_statistics(
                    db,
                    customer_id,
                    window_30d,
                )

                features.update(amount_statistics)

                feature_status[
                    "average_transaction_amount_30d"
                ] = "complete"

                feature_status[
                    "max_transaction_amount_30d"
                ] = "complete"

            else:
                feature_status[
                    "average_transaction_amount_30d"
                ] = "no_transactions"

                feature_status[
                    "max_transaction_amount_30d"
                ] = "no_transactions"

        else:
            feature_status["transaction_count_30d"] = (
                "insufficient_history"
            )

            feature_status[
                "average_transaction_amount_30d"
            ] = "insufficient_history"

            feature_status[
                "max_transaction_amount_30d"
            ] = "insufficient_history"

        return {
            "customer_id": customer_id,
            "as_of": context["as_of"],
            "feature_pipeline_version": context[
                "feature_pipeline_version"
            ],
            "features": features,
            "feature_status": feature_status,
        }

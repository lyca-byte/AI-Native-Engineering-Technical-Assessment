
from datetime import timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
)
from app.models import CustomerProfile, LoginEvent, Transaction


class NewDeviceFeatureService:
    """Calculate the number of newly used devices within 7 days."""

    @staticmethod
    def normalize_datetime_for_comparison(value):
        """Normalize datetime values to UTC for comparison."""

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def has_sufficient_customer_history(
        cls,
        customer,
        window_start,
    ):
        """
        Check whether the available dataset covers the customer's
        device history needed before the 7-day observation window.

        Customers registered before the dataset activity period are
        excluded because earlier device usage may be unavailable.
        """

        registration_date = cls.normalize_datetime_for_comparison(
            customer.registration_date
        )

        normalized_window_start = cls.normalize_datetime_for_comparison(
            window_start
        )

        return (
            registration_date >= ACTIVITY_START_UTC
            and registration_date < normalized_window_start
        )

    @classmethod
    def calculate_features(
        cls,
        db: Session,
        customer_id: str,
        context: dict,
    ):
        """
        Count devices first used by the customer within the 7-day window.

        A device is considered new when it appears in the current window
        but does not appear in any earlier customer activity available
        since the customer's registration date.
        """

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(f"Customer not found: {customer_id}")

        window = context["windows"]["7d"]
        feature_name = "new_device_count_7d"

        result_metadata = {
            "customer_id": customer_id,
            "as_of": context["as_of"],
            "feature_pipeline_version": (
                context["feature_pipeline_version"]
            ),
        }

        if window["status"] != "complete":
            return {
                **result_metadata,
                "features": {
                    feature_name: None,
                },
                "feature_status": {
                    feature_name: "insufficient_history",
                },
            }

        window_start = window["window_start"]
        window_end = window["window_end"]

        if not cls.has_sufficient_customer_history(
            customer,
            window_start,
        ):
            return {
                **result_metadata,
                "features": {
                    feature_name: None,
                },
                "feature_status": {
                    feature_name: "insufficient_history",
                },
            }

        previous_login_devices = db.execute(
            select(LoginEvent.device_id).where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp < window_start,
            )
        ).scalars().all()

        previous_transaction_devices = db.execute(
            select(Transaction.device_id).where(
                Transaction.customer_id == customer_id,
                Transaction.transaction_timestamp < window_start,
            )
        ).scalars().all()

        previously_used_devices = (
            set(previous_login_devices)
            | set(previous_transaction_devices)
        )

        recent_login_devices = db.execute(
            select(LoginEvent.device_id).where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
            )
        ).scalars().all()

        recent_transaction_devices = db.execute(
            select(Transaction.device_id).where(
                Transaction.customer_id == customer_id,
                Transaction.transaction_timestamp >= window_start,
                Transaction.transaction_timestamp < window_end,
            )
        ).scalars().all()

        recently_used_devices = (
            set(recent_login_devices)
            | set(recent_transaction_devices)
        )

        new_devices = recently_used_devices - previously_used_devices

        if not recently_used_devices:
            status = "no_activity"
        else:
            status = "complete"

        return {
            **result_metadata,
            "features": {
                feature_name: len(new_devices),
            },
            "feature_status": {
                feature_name: status,
            },
        }

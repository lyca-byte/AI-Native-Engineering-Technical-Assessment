
from datetime import timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
    FeatureEngineeringService,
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
    def has_complete_customer_history(cls, customer, as_of):
        """
        Check whether the available dataset covers the customer's
        full activity history from registration until as_of.
        """

        registration_date = cls.normalize_datetime_for_comparison(
            customer.registration_date
        )

        # The dataset must cover the customer's history from registration.
        return (
            registration_date >= ACTIVITY_START_UTC
            and registration_date <= as_of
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

        # Check dataset-level coverage of the requested 7-day window.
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

        # Check whether the dataset contains the customer's full
        # activity history from registration until as_of.
        if not cls.has_complete_customer_history(
            customer,
            context["as_of"],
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

        window_start = window["window_start"]
        window_end = window["window_end"]

        # Retrieve devices used before the 7-day window from login events.
        previous_login_devices = db.execute(
            select(LoginEvent.device_id).where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp < window_start,
            )
        ).scalars().all()

        # Retrieve devices used before the 7-day window from transactions.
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

        # Retrieve devices used within the 7-day window from login events.
        recent_login_devices = db.execute(
            select(LoginEvent.device_id).where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
            )
        ).scalars().all()

        # Retrieve devices used within the 7-day window from transactions.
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

        # A new device appears in recent activity but not in prior history.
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


from datetime import timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
)
from app.models import CustomerProfile, LoginEvent, Transaction


class DeviceIPFeatureService:
    """Calculate device and IP-related behavioral features."""

    @staticmethod
    def normalize_datetime_for_comparison(value):
        """Normalize datetime values to UTC for comparison."""

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def has_complete_customer_history(cls, customer, window):
        """Check whether customer registration covers the full window."""

        registration_date = cls.normalize_datetime_for_comparison(
            customer.registration_date
        )

        return registration_date <= window["window_start"]

    @classmethod
    def calculate_features(
        cls,
        db: Session,
        customer_id: str,
        context: dict,
    ):
        """
        Calculate distinct devices and distinct IP addresses
        within the 30-day feature window.
        """

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(f"Customer not found: {customer_id}")

        window = context["windows"]["30d"]

        feature_names = (
            "distinct_devices_30d",
            "distinct_ip_count_30d",
        )

        result_metadata = {
            "customer_id": customer_id,
            "as_of": context["as_of"],
            "feature_pipeline_version": (
                context["feature_pipeline_version"]
            ),
        }

        # Check dataset-level history coverage.
        if window["status"] != "complete":
            return {
                **result_metadata,
                "features": {
                    feature_name: None
                    for feature_name in feature_names
                },
                "feature_status": {
                    feature_name: "insufficient_history"
                    for feature_name in feature_names
                },
            }

        # Check whether customer registration covers the full window.
        if not cls.has_complete_customer_history(customer, window):
            return {
                **result_metadata,
                "features": {
                    feature_name: None
                    for feature_name in feature_names
                },
                "feature_status": {
                    feature_name: "insufficient_history"
                    for feature_name in feature_names
                },
            }

        window_start = window["window_start"]
        window_end = window["window_end"]

        # Retrieve device IDs from login events.
        login_device_ids = db.execute(
            select(LoginEvent.device_id).where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
            )
        ).scalars().all()

        # Retrieve device IDs from transactions.
        transaction_device_ids = db.execute(
            select(Transaction.device_id).where(
                Transaction.customer_id == customer_id,
                Transaction.transaction_timestamp >= window_start,
                Transaction.transaction_timestamp < window_end,
            )
        ).scalars().all()

        # Merge both activity sources before counting unique devices.
        distinct_device_ids = (
            set(login_device_ids) | set(transaction_device_ids)
        )

        # Count login events to distinguish no login activity
        # from a customer who has login activity.
        total_login_count = db.scalar(
            select(func.count())
            .select_from(LoginEvent)
            .where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
            )
        ) or 0

        # Count unique IP addresses from login events only.
        distinct_ip_count = db.scalar(
            select(func.count(func.distinct(LoginEvent.ip_address)))
            .where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
            )
        ) or 0

        device_status = (
            "complete" if distinct_device_ids else "no_activity"
        )

        ip_status = (
            "complete" if total_login_count > 0 else "no_login_events"
        )

        return {
            **result_metadata,
            "features": {
                "distinct_devices_30d": len(distinct_device_ids),
                "distinct_ip_count_30d": distinct_ip_count,
            },
            "feature_status": {
                "distinct_devices_30d": device_status,
                "distinct_ip_count_30d": ip_status,
            },
        }

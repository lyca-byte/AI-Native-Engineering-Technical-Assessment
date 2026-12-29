
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
)
from app.models import CustomerProfile, LoginEvent


class LoginFeatureService:
    """Calculate login-related behavioral features for a customer."""

    @staticmethod
    def normalize_datetime_for_comparison(value):
        """Normalize datetime values to UTC for comparison."""

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def has_complete_customer_history(cls, customer, window):
        """
        Check whether the customer has existed throughout
        the requested feature window.
        """

        registration_date = cls.normalize_datetime_for_comparison(
            customer.registration_date
        )

        window_start = window["window_start"]

        return registration_date <= window_start

    @classmethod
    def calculate_features(
        cls,
        db: Session,
        customer_id: str,
        context: dict,
    ):
        """
        Calculate failed login count within the 7-day window.

        Returns customer metadata, feature values,
        pipeline version, and feature availability status.
        """

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            raise ValueError(
                f"Customer not found: {customer_id}"
            )

        window = context["windows"]["7d"]

        feature_name = "failed_login_count_7d"

        # Check dataset-level history coverage.
        if window["status"] != "complete":
            return {
                "customer_id": customer_id,
                "as_of": context["as_of"],
                "feature_pipeline_version": (
                    context["feature_pipeline_version"]
                ),
                "features": {
                    feature_name: None,
                },
                "feature_status": {
                    feature_name: "insufficient_history",
                },
            }

        # Check whether customer registration history
        # covers the requested 7-day window.
        if not cls.has_complete_customer_history(
            customer,
            window,
        ):
            return {
                "customer_id": customer_id,
                "as_of": context["as_of"],
                "feature_pipeline_version": (
                    context["feature_pipeline_version"]
                ),
                "features": {
                    feature_name: None,
                },
                "feature_status": {
                    feature_name: "insufficient_history",
                },
            }

        window_start = window["window_start"]
        window_end = window["window_end"]

        # Count all login events within the window.
        total_login_count = db.scalar(
            select(func.count())
            .select_from(LoginEvent)
            .where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
            )
        ) or 0

        # Count only failed login events.
        failed_login_count = db.scalar(
            select(func.count())
            .select_from(LoginEvent)
            .where(
                LoginEvent.customer_id == customer_id,
                LoginEvent.event_timestamp >= window_start,
                LoginEvent.event_timestamp < window_end,
                LoginEvent.login_status == "Failed",
            )
        ) or 0

        if total_login_count == 0:
            status = "no_login_events"
        else:
            status = "complete"

        return {
            "customer_id": customer_id,
            "as_of": context["as_of"],
            "feature_pipeline_version": (
                context["feature_pipeline_version"]
            ),
            "features": {
                feature_name: failed_login_count,
            },
            "feature_status": {
                feature_name: status,
            },
        }

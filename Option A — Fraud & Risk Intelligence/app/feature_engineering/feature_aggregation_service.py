
from sqlalchemy.orm import Session

from app.feature_engineering.transaction_feature_service import (
    TransactionFeatureService,
)
from app.feature_engineering.login_feature_service import (
    LoginFeatureService,
)
from app.feature_engineering.device_ip_feature_service import (
    DeviceIPFeatureService,
)
from app.feature_engineering.new_device_feature_service import (
    NewDeviceFeatureService,
)


class FeatureAggregationService:
    """Aggregate all customer behavioral features into one result."""

    FEATURE_NAMES = (
        "transaction_count_7d",
        "transaction_count_30d",
        "average_transaction_amount_30d",
        "max_transaction_amount_30d",
        "failed_login_count_7d",
        "distinct_devices_30d",
        "new_device_count_7d",
        "distinct_ip_count_30d",
    )

    @classmethod
    def calculate_features(
        cls,
        db: Session,
        customer_id: str,
        context: dict,
    ):
        """
        Calculate and combine all required features for one customer.

        Every feature service receives the same customer ID and context
        to ensure consistent point-in-time calculations.
        """

        service_results = [
            TransactionFeatureService.calculate_features(
                db,
                customer_id,
                context,
            ),
            LoginFeatureService.calculate_features(
                db,
                customer_id,
                context,
            ),
            DeviceIPFeatureService.calculate_features(
                db,
                customer_id,
                context,
            ),
            NewDeviceFeatureService.calculate_features(
                db,
                customer_id,
                context,
            ),
        ]

        aggregated_features = {}
        aggregated_status = {}

        for result in service_results:
            aggregated_features.update(result["features"])
            aggregated_status.update(result["feature_status"])

        # Verify that all required features are returned.
        missing_features = (
            set(cls.FEATURE_NAMES) - set(aggregated_features)
        )

        if missing_features:
            raise ValueError(
                "Feature aggregation is incomplete. Missing features: "
                + ", ".join(sorted(missing_features))
            )

        # Keep the output structure deterministic.
        ordered_features = {
            feature_name: aggregated_features[feature_name]
            for feature_name in cls.FEATURE_NAMES
        }

        ordered_status = {
            feature_name: aggregated_status[feature_name]
            for feature_name in cls.FEATURE_NAMES
        }

        return {
            "customer_id": customer_id,
            "as_of": context["as_of"],
            "feature_pipeline_version": (
                context["feature_pipeline_version"]
            ),
            "features": ordered_features,
            "feature_status": ordered_status,
        }

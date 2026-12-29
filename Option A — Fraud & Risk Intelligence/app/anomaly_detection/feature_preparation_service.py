
from collections.abc import Iterable, Mapping
from typing import Any

import pandas as pd
from sklearn.impute import SimpleImputer


# All features produced by the Feature Engineering pipeline.
FEATURE_COLUMNS = (
    "transaction_count_7d",
    "transaction_count_30d",
    "average_transaction_amount_30d",
    "max_transaction_amount_30d",
    "failed_login_count_7d",
    "distinct_devices_30d",
    "new_device_count_7d",
    "distinct_ip_count_30d",
)

# Features selected as Isolation Forest model inputs.
# new_device_count_7d is excluded because its historical coverage
# cannot be established for the available synthetic dataset.
MODEL_FEATURE_COLUMNS = (
    "transaction_count_7d",
    "transaction_count_30d",
    "average_transaction_amount_30d",
    "max_transaction_amount_30d",
    "failed_login_count_7d",
    "distinct_devices_30d",
    "distinct_ip_count_30d",
)

EXCLUDED_FEATURES = {
    "new_device_count_7d",
}

COUNT_FEATURES = {
    "transaction_count_7d",
    "transaction_count_30d",
    "failed_login_count_7d",
    "distinct_devices_30d",
    "new_device_count_7d",
    "distinct_ip_count_30d",
}

AMOUNT_FEATURES = {
    "average_transaction_amount_30d",
    "max_transaction_amount_30d",
}

VALID_FEATURE_STATUSES = {
    "complete",
    "no_transactions",
    "no_login_events",
    "no_activity",
    "insufficient_history",
}


class FeaturePreparationService:
    """Prepare customer features for Isolation Forest."""

    @staticmethod
    def create_feature_imputer() -> SimpleImputer:
        """
        Create a median imputer with missing-value indicators.

        Fit this imputer on training data only.
        Reuse the fitted instance during inference.
        """
        return SimpleImputer(
            strategy="median",
            add_indicator=True,
            keep_empty_features=True,
        )

    @staticmethod
    def validate_snapshot(snapshot: Mapping[str, Any]) -> None:
        """Validate the structure of a persisted feature snapshot."""

        required_fields = {
            "customer_id",
            "features",
            "feature_status",
        }

        missing_fields = required_fields - set(snapshot.keys())

        if missing_fields:
            raise ValueError(
                f"Snapshot is missing required fields: "
                f"{sorted(missing_fields)}"
            )

        if not snapshot["customer_id"]:
            raise ValueError("customer_id must not be empty.")

        if not isinstance(snapshot["features"], Mapping):
            raise TypeError("features must be a mapping.")

        if not isinstance(snapshot["feature_status"], Mapping):
            raise TypeError("feature_status must be a mapping.")

        missing_features = set(FEATURE_COLUMNS) - set(
            snapshot["features"].keys()
        )

        missing_statuses = set(FEATURE_COLUMNS) - set(
            snapshot["feature_status"].keys()
        )

        if missing_features:
            raise ValueError(
                f"Missing feature values: {sorted(missing_features)}"
            )

        if missing_statuses:
            raise ValueError(
                f"Missing feature statuses: {sorted(missing_statuses)}"
            )

    @staticmethod
    def validate_feature_value(
        feature_name: str,
        value: Any,
        status: str,
    ) -> float | None:
        """Validate and normalize one feature value."""

        if status not in VALID_FEATURE_STATUSES:
            raise ValueError(
                f"Unknown status '{status}' for feature '{feature_name}'."
            )

        if status == "insufficient_history":
            return None

        if value is None:
            if (
                feature_name in AMOUNT_FEATURES
                and status in {"no_transactions", "no_activity"}
            ):
                return None

            raise ValueError(
                f"Feature '{feature_name}' is missing "
                f"despite status '{status}'."
            )

        if isinstance(value, bool):
            raise ValueError(
                f"Feature '{feature_name}' must be numeric, not boolean."
            )

        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"Feature '{feature_name}' must contain a numeric value."
            ) from None

        if not pd.notna(numeric_value):
            raise ValueError(
                f"Feature '{feature_name}' contains an invalid numeric value."
            )

        if numeric_value < 0:
            raise ValueError(
                f"Feature '{feature_name}' must not be negative."
            )

        if feature_name in COUNT_FEATURES:
            if not numeric_value.is_integer():
                raise ValueError(
                    f"Count feature '{feature_name}' must be an integer."
                )

        return numeric_value

    @classmethod
    def prepare_feature_dataset(
        cls,
        feature_snapshots: Iterable[Mapping[str, Any]],
    ) -> dict[str, Any]:
        """
        Prepare eligible and excluded customer records.

        All eight source features and statuses must exist.
        Only seven selected model features determine eligibility.

        Returns:
            eligible: DataFrame with customer_id and seven model features.
            excluded: Customers with insufficient model feature history.
            summary: Dataset preparation statistics.
        """

        eligible_records = []
        excluded_records = []
        seen_customer_ids = set()

        records_read = 0

        for snapshot in feature_snapshots:
            records_read += 1

            cls.validate_snapshot(snapshot)

            customer_id = snapshot["customer_id"]

            if customer_id in seen_customer_ids:
                raise ValueError(
                    f"Duplicate customer snapshot: {customer_id}"
                )

            seen_customer_ids.add(customer_id)

            feature_values = {}
            insufficient_features = []

            # Validate every source feature status.
            # The excluded feature is not used for model eligibility.
            for feature_name in FEATURE_COLUMNS:
                status = snapshot["feature_status"][feature_name]

                if status not in VALID_FEATURE_STATUSES:
                    raise ValueError(
                        f"Unknown status '{status}' "
                        f"for feature '{feature_name}'."
                    )

                if feature_name in EXCLUDED_FEATURES:
                    continue

                value = snapshot["features"][feature_name]

                if status == "insufficient_history":
                    insufficient_features.append(feature_name)
                    continue

                feature_values[feature_name] = (
                    cls.validate_feature_value(
                        feature_name=feature_name,
                        value=value,
                        status=status,
                    )
                )

            if insufficient_features:
                excluded_records.append(
                    {
                        "customer_id": customer_id,
                        "exclusion_reason": "insufficient_history",
                        "insufficient_features": insufficient_features,
                    }
                )
                continue

            eligible_records.append(
                {
                    "customer_id": customer_id,
                    **feature_values,
                }
            )

        eligible_dataframe = pd.DataFrame(
            eligible_records,
            columns=["customer_id", *MODEL_FEATURE_COLUMNS],
        )

        summary = {
            "records_read": records_read,
            "records_eligible": len(eligible_records),
            "records_excluded": len(excluded_records),
            "source_feature_count": len(FEATURE_COLUMNS),
            "feature_count": len(MODEL_FEATURE_COLUMNS),
            "feature_columns": list(MODEL_FEATURE_COLUMNS),
            "excluded_features": sorted(EXCLUDED_FEATURES),
        }

        return {
            "eligible": eligible_dataframe,
            "excluded": excluded_records,
            "summary": summary,
        }

    @staticmethod
    def create_feature_matrix(
        eligible_dataframe: pd.DataFrame,
    ) -> pd.DataFrame:
        """Select only the seven Isolation Forest input features."""

        missing_columns = set(MODEL_FEATURE_COLUMNS) - set(
            eligible_dataframe.columns
        )

        if missing_columns:
            raise ValueError(
                f"Missing model input columns: {sorted(missing_columns)}"
            )

        return eligible_dataframe.loc[
            :, MODEL_FEATURE_COLUMNS
        ].copy()

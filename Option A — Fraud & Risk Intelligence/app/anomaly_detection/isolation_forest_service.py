from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from app.anomaly_detection.feature_preparation_service import (
    MODEL_FEATURE_COLUMNS,
    FeaturePreparationService,
)


class IsolationForestService:
    """
    Create and validate the Isolation Forest machine learning pipeline.

    Training and anomaly scoring are handled in later pipeline steps.
    """

    MODEL_VERSION = "iforest_v1.0"
    FEATURE_PIPELINE_VERSION = "feature_pipeline_v1.0"

    MODEL_PARAMETERS = {
        "n_estimators": 200,
        "max_samples": "auto",
        "contamination": "auto",
        "random_state": 42,
        "n_jobs": -1,
    }

    @classmethod
    def create_pipeline(cls) -> Pipeline:
        """
        Create an unfitted preprocessing and Isolation Forest pipeline.

        The imputer is fitted only when the pipeline is trained.
        The fitted imputer will then be reused during inference.
        """

        imputer = FeaturePreparationService.create_feature_imputer()

        model = IsolationForest(
            **cls.MODEL_PARAMETERS
        )

        return Pipeline(
            steps=[
                ("imputer", imputer),
                ("model", model),
            ]
        )

    @staticmethod
    def validate_feature_matrix(
        feature_matrix: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Validate and normalize the feature matrix before model processing.

        Requirements:
        - Input must be a non-empty pandas DataFrame.
        - All seven model features must exist in the expected order.
        - Feature values must be numeric and non-negative.
        - NaN values are allowed because the pipeline imputer handles them.
        - Infinite values are not allowed.
        """

        if not isinstance(feature_matrix, pd.DataFrame):
            raise TypeError(
                "feature_matrix must be a pandas DataFrame."
            )

        if feature_matrix.empty:
            raise ValueError(
                "feature_matrix must not be empty."
            )

        if feature_matrix.columns.duplicated().any():
            raise ValueError(
                "feature_matrix must not contain duplicate columns."
            )

        expected_columns = list(MODEL_FEATURE_COLUMNS)
        actual_columns = list(feature_matrix.columns)

        if actual_columns != expected_columns:
            raise ValueError(
                "Feature columns do not match the expected model input. "
                f"Expected: {expected_columns}. "
                f"Received: {actual_columns}."
            )

        validated_matrix = feature_matrix.copy()

        for column in MODEL_FEATURE_COLUMNS:
            if validated_matrix[column].map(
                lambda value: isinstance(value, (bool, np.bool_))
            ).any():
                raise ValueError(
                    f"Feature '{column}' must contain numeric values, "
                    "not booleans."
                )

            try:
                validated_matrix[column] = pd.to_numeric(
                    validated_matrix[column],
                    errors="raise",
                )
            except (TypeError, ValueError):
                raise ValueError(
                    f"Feature '{column}' must contain numeric values."
                ) from None

            values = validated_matrix[column].to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            if np.isinf(values).any():
                raise ValueError(
                    f"Feature '{column}' contains an infinite value."
                )

            non_missing_values = values[~np.isnan(values)]

            if (non_missing_values < 0).any():
                raise ValueError(
                    f"Feature '{column}' must not contain negative values."
                )

        return validated_matrix

    @classmethod
    def get_model_configuration(cls) -> dict[str, Any]:
        """
        Return model configuration metadata.

        This metadata will be reused when saving the model artifact.
        """

        return {
            "model_version": cls.MODEL_VERSION,
            "feature_pipeline_version": cls.FEATURE_PIPELINE_VERSION,
            "algorithm": "IsolationForest",
            "feature_columns": list(MODEL_FEATURE_COLUMNS),
            "source_feature_count": 8,
            "model_feature_count": len(MODEL_FEATURE_COLUMNS),
            "excluded_features": ["new_device_count_7d"],
            "preprocessing": {
                "imputer": "SimpleImputer",
                "strategy": "median",
                "add_indicator": True,
                "keep_empty_features": True,
            },
            "model_parameters": cls.MODEL_PARAMETERS.copy(),
        }

import json
import os
from pathlib import Path
from typing import Any

import joblib
from sklearn.pipeline import Pipeline
from sklearn.utils.validation import check_is_fitted

from app.core.config import settings
from app.anomaly_detection.isolation_forest_service import (
    IsolationForestService,
)


class ModelPersistenceService:
    """
    Save and load trained Isolation Forest pipelines and metadata.

    The fitted preprocessing pipeline and model are stored together
    to ensure consistent preprocessing during inference.
    """

    @staticmethod
    def _validate_training_result(
        training_result: dict[str, Any],
    ) -> tuple[Pipeline, dict[str, Any]]:
        if not isinstance(training_result, dict):
            raise TypeError(
                "training_result must be a dictionary."
            )

        pipeline = training_result.get("pipeline")
        metadata = training_result.get("metadata")

        if not isinstance(pipeline, Pipeline):
            raise TypeError(
                "Training result must contain a sklearn Pipeline."
            )

        if not isinstance(metadata, dict):
            raise TypeError(
                "Training result must contain metadata."
            )

        required_metadata = [
            "model_version",
            "feature_pipeline_version",
            "training_as_of",
            "training_records",
            "training_status",
        ]

        for field in required_metadata:
            if field not in metadata:
                raise ValueError(
                    f"Training metadata is missing '{field}'."
                )

        if metadata["training_status"] != "completed":
            raise ValueError(
                "Only completed training results can be saved."
            )

        if (
            metadata["model_version"]
            != IsolationForestService.MODEL_VERSION
        ):
            raise ValueError(
                "Training result model version does not match "
                "the current model version."
            )

        if (
            metadata["feature_pipeline_version"]
            != IsolationForestService.FEATURE_PIPELINE_VERSION
        ):
            raise ValueError(
                "Training result feature pipeline version does not "
                "match the current feature pipeline version."
            )

        if pipeline.steps[0][0] != "imputer":
            raise ValueError(
                "Pipeline must contain the expected imputer step."
            )

        if pipeline.steps[-1][0] != "model":
            raise ValueError(
                "Pipeline must contain the expected model step."
            )

        try:
            check_is_fitted(pipeline.named_steps["imputer"])
            check_is_fitted(pipeline.named_steps["model"])
        except Exception as exc:
            raise ValueError(
                "Cannot save an unfitted model pipeline."
            ) from exc

        return pipeline, metadata

    @classmethod
    def save(
        cls,
        training_result: dict[str, Any],
        model_path: Path | None = None,
        config_path: Path | None = None,
    ) -> dict[str, Any]:
        """
        Save a fitted pipeline and its configuration.

        Optional paths allow tests to use temporary directories
        without modifying the project's actual model artifacts.
        """

        pipeline, training_metadata = (
            cls._validate_training_result(training_result)
        )

        model_path = Path(
            model_path or settings.ANOMALY_MODEL_PATH
        )

        config_path = Path(
            config_path or settings.ANOMALY_MODEL_CONFIG_PATH
        )

        if model_path.resolve() == config_path.resolve():
            raise ValueError(
                "Model and configuration paths must be different."
            )

        model_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        config_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        model_temp_path = model_path.with_name(
            model_path.name + ".tmp"
        )

        config_temp_path = config_path.with_name(
            config_path.name + ".tmp"
        )

        model_configuration = (
            IsolationForestService.get_model_configuration()
        )

        configuration = {
            "artifact_filename": model_path.name,
            "model_configuration": model_configuration,
            "training_metadata": training_metadata,
        }

        try:
            # Write temporary artifacts first.
            joblib.dump(
                pipeline,
                model_temp_path,
            )

            with config_temp_path.open(
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(
                    configuration,
                    file,
                    indent=4,
                    sort_keys=True,
                )

            # Replace the target files after both temporary
            # artifacts have been written successfully.
            os.replace(
                model_temp_path,
                model_path,
            )

            os.replace(
                config_temp_path,
                config_path,
            )

        finally:
            # Remove leftover temporary files if an error occurs.
            model_temp_path.unlink(missing_ok=True)
            config_temp_path.unlink(missing_ok=True)

        return {
            "model_path": str(model_path),
            "config_path": str(config_path),
            "model_version": training_metadata["model_version"],
            "training_records": training_metadata["training_records"],
            "status": "saved",
        }

    @staticmethod
    def load(
        model_path: Path | None = None,
        config_path: Path | None = None,
    ) -> dict[str, Any]:
        """
        Load a saved pipeline and its configuration.

        The loaded pipeline is checked to ensure that its
        preprocessing and model components remain fitted.
        """

        model_path = Path(
            model_path or settings.ANOMALY_MODEL_PATH
        )

        config_path = Path(
            config_path or settings.ANOMALY_MODEL_CONFIG_PATH
        )

        if not model_path.is_file():
            raise FileNotFoundError(
                f"Model artifact not found: {model_path}"
            )

        if not config_path.is_file():
            raise FileNotFoundError(
                f"Model configuration not found: {config_path}"
            )

        with config_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            configuration = json.load(file)

        model_configuration = configuration.get(
            "model_configuration"
        )

        training_metadata = configuration.get(
            "training_metadata"
        )

        if not isinstance(model_configuration, dict):
            raise ValueError(
                "Invalid model configuration."
            )

        if not isinstance(training_metadata, dict):
            raise ValueError(
                "Invalid training metadata."
            )

        if (
            model_configuration.get("model_version")
            != IsolationForestService.MODEL_VERSION
        ):
            raise ValueError(
                "Saved model version is not supported."
            )

        if (
            model_configuration.get("feature_pipeline_version")
            != IsolationForestService.FEATURE_PIPELINE_VERSION
        ):
            raise ValueError(
                "Saved feature pipeline version is not supported."
            )

        if (
            model_configuration.get("feature_columns")
            != IsolationForestService.get_model_configuration()[
                "feature_columns"
            ]
        ):
            raise ValueError(
                "Saved model feature columns do not match "
                "the current model configuration."
            )

        if (
            configuration.get("artifact_filename")
            != model_path.name
        ):
            raise ValueError(
                "Model artifact filename does not match "
                "the configuration."
            )

        pipeline = joblib.load(model_path)

        if not isinstance(pipeline, Pipeline):
            raise TypeError(
                "Saved artifact is not a sklearn Pipeline."
            )

        if (
            "imputer" not in pipeline.named_steps
            or "model" not in pipeline.named_steps
        ):
            raise ValueError(
                "Saved pipeline does not contain the expected steps."
            )

        try:
            check_is_fitted(pipeline.named_steps["imputer"])
            check_is_fitted(pipeline.named_steps["model"])
        except Exception as exc:
            raise ValueError(
                "Loaded pipeline is not fitted."
            ) from exc

        return {
            "pipeline": pipeline,
            "model_configuration": model_configuration,
            "training_metadata": training_metadata,
            "status": "loaded",
        }

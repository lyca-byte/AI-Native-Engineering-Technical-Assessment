
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session
from sklearn.pipeline import Pipeline

from app.anomaly_detection.anomaly_dataset_service import (
    AnomalyDatasetService,
    FEATURE_PIPELINE_VERSION,
)
from app.anomaly_detection.isolation_forest_service import (
    IsolationForestService,
)


class ModelTrainingService:
    """
    Orchestrate Isolation Forest model training.

    This service:
    1. Loads one consistent point-in-time feature dataset.
    2. Validates the selected model feature matrix.
    3. Creates and fits the preprocessing-model pipeline.
    4. Returns the fitted pipeline and training metadata.

    Model persistence is handled separately.
    """

    @classmethod
    def train(
        cls,
        db: Session,
        as_of: datetime,
        feature_pipeline_version: str = FEATURE_PIPELINE_VERSION,
    ) -> dict[str, Any]:
        """
        Train Isolation Forest using eligible customer snapshots.

        Training data is loaded exclusively from persisted customer
        feature snapshots. Reviewed outcomes and legacy_blocked are
        not used as training inputs or labels.
        """

        dataset = AnomalyDatasetService.build_dataset(
            db=db,
            as_of=as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        feature_matrix = (
            IsolationForestService.validate_feature_matrix(
                dataset["feature_matrix"]
            )
        )

        if len(feature_matrix) < 2:
            raise ValueError(
                "At least two eligible customer records are required "
                "to train Isolation Forest."
            )

        pipeline = IsolationForestService.create_pipeline()

        pipeline.fit(feature_matrix)

        normalized_as_of = dataset["as_of"]

        metadata = {
            "model_version": IsolationForestService.MODEL_VERSION,
            "feature_pipeline_version": feature_pipeline_version,
            "algorithm": "IsolationForest",
            "training_as_of": normalized_as_of.isoformat(),
            "training_records": len(feature_matrix),
            "excluded_records": len(dataset["excluded"]),
            "source_feature_count": 8,
            "model_feature_count": len(feature_matrix.columns),
            "feature_columns": list(feature_matrix.columns),
            "excluded_features": dataset["excluded_features"],
            "model_parameters": (
                IsolationForestService.MODEL_PARAMETERS.copy()
            ),
            "training_status": "completed",
        }

        return {
            "pipeline": pipeline,
            "metadata": metadata,
            "dataset_summary": dataset["summary"],
        }

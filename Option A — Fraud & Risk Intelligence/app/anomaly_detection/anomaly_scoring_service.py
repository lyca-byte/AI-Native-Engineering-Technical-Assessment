
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session
from sklearn.utils.validation import check_is_fitted

from app.anomaly_detection.anomaly_dataset_service import (
    AnomalyDatasetService,
    FEATURE_PIPELINE_VERSION,
)
from app.anomaly_detection.isolation_forest_service import (
    IsolationForestService,
)


class AnomalyScoringService:
    """
    Generate anomaly scores and statistical outlier labels using
    an already-trained Isolation Forest pipeline.

    This service never fits or refits the model.
    """

    @classmethod
    def generate_scores(
        cls,
        db: Session,
        training_result: dict[str, Any],
        as_of: datetime,
        feature_pipeline_version: str = FEATURE_PIPELINE_VERSION,
    ) -> dict[str, Any]:
        """Generate anomaly scores for eligible customer snapshots."""

        if not isinstance(training_result, dict):
            raise TypeError(
                "training_result must be a dictionary."
            )

        pipeline = training_result.get("pipeline")
        training_metadata = training_result.get("metadata")

        if pipeline is None:
            raise ValueError(
                "Training result does not contain a model pipeline."
            )

        if not isinstance(training_metadata, dict):
            raise ValueError(
                "Training result does not contain valid metadata."
            )

        if (
            training_metadata.get("model_version")
            != IsolationForestService.MODEL_VERSION
        ):
            raise ValueError(
                "Trained model version does not match the "
                "current Isolation Forest service version."
            )

        if (
            training_metadata.get("feature_pipeline_version")
            != feature_pipeline_version
        ):
            raise ValueError(
                "Scoring feature pipeline version does not match "
                "the trained model's feature pipeline version."
            )

        if not hasattr(pipeline, "named_steps"):
            raise TypeError(
                "The trained model must be a scikit-learn Pipeline."
            )

        if (
            "imputer" not in pipeline.named_steps
            or "model" not in pipeline.named_steps
        ):
            raise ValueError(
                "The trained pipeline must contain imputer and model steps."
            )

        imputer = pipeline.named_steps["imputer"]
        model = pipeline.named_steps["model"]

        try:
            check_is_fitted(imputer)
            check_is_fitted(model)
        except (TypeError, ValueError):
            raise ValueError(
                "The supplied pipeline has not been fully fitted."
            ) from None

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

        eligible = dataset["eligible"]

        if len(eligible) != len(feature_matrix):
            raise ValueError(
                "Eligible customer records and feature matrix "
                "have inconsistent lengths."
            )

        customer_ids = eligible["customer_id"].reset_index(drop=True)

        if customer_ids.isna().any():
            raise ValueError(
                "Eligible customer records contain missing customer IDs."
            )

        if customer_ids.duplicated().any():
            raise ValueError(
                "Eligible customer records contain duplicate customer IDs."
            )

        # Higher values from decision_function indicate more normal samples.
        decision_scores = pipeline.decision_function(
            feature_matrix
        )

        # Reverse the direction so higher values mean more anomalous.
        anomaly_scores = -decision_scores

        # Isolation Forest returns -1 for statistical outliers
        # and 1 for inliers.
        predictions = pipeline.predict(feature_matrix)
        is_anomaly = predictions == -1

        if not np.isfinite(anomaly_scores).all():
            raise ValueError(
                "Generated anomaly scores contain non-finite values."
            )

        normalized_as_of = dataset["as_of"]

        scores_dataframe = pd.DataFrame(
            {
                "customer_id": customer_ids,
                "as_of": normalized_as_of,
                "decision_function_score": decision_scores,
                "anomaly_score": anomaly_scores,
                "is_anomaly": is_anomaly,
                "model_version": IsolationForestService.MODEL_VERSION,
                "feature_pipeline_version": feature_pipeline_version,
            }
        )

        scoring_metadata = {
            "model_version": IsolationForestService.MODEL_VERSION,
            "feature_pipeline_version": feature_pipeline_version,
            "scoring_as_of": normalized_as_of.isoformat(),
            "scored_records": len(scores_dataframe),
            "excluded_records": len(dataset["excluded"]),
            "model_feature_count": len(feature_matrix.columns),
            "feature_columns": list(feature_matrix.columns),
            "score_definition": "-decision_function",
            "score_interpretation": (
                "Higher values indicate more anomalous behavior "
                "relative to the training data."
            ),
            "classification_definition": (
                "Isolation Forest predict(): -1 = statistical outlier, "
                "1 = inlier."
            ),
            "is_probability": False,
            "scoring_status": "completed",
        }

        return {
            "scores": scores_dataframe,
            "metadata": scoring_metadata,
            "dataset_summary": dataset["summary"],
        }

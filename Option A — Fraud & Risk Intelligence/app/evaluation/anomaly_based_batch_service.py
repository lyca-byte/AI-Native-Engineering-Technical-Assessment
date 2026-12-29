
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.anomaly_detection.anomaly_dataset_service import (
    AnomalyDatasetService,
    FEATURE_PIPELINE_VERSION,
)
from app.anomaly_detection.anomaly_scoring_service import (
    AnomalyScoringService,
)
from app.anomaly_detection.anomaly_ranking_service import (
    AnomalyRankingService,
)
from app.anomaly_detection.model_persistence_service import (
    ModelPersistenceService,
)


class AnomalyBasedBatchService:
    """
    Orchestrate batch anomaly evaluation using a persisted model.

    This service:
    1. Loads an already-trained Isolation Forest model.
    2. Validates its training metadata against the evaluation cohort.
    3. Generates anomaly scores without retraining the model.
    4. Ranks eligible customers.
    5. Preserves excluded customer records and their reasons.
    """

    @staticmethod
    def normalize_as_of(as_of: datetime) -> datetime:
        """Validate and normalize an as_of timestamp to UTC."""

        return AnomalyDatasetService.normalize_as_of(as_of)

    @classmethod
    def evaluate_batch(
        cls,
        db: Session,
        as_of: datetime,
        feature_pipeline_version: str = FEATURE_PIPELINE_VERSION,
    ) -> dict[str, Any]:
        """
        Evaluate one point-in-time customer cohort using the
        previously persisted Isolation Forest model.

        The training and scoring as_of timestamps must match
        for this Phase 8 same-cohort evaluation.
        """

        normalized_as_of = cls.normalize_as_of(as_of)

        if not feature_pipeline_version:
            raise ValueError(
                "Feature pipeline version must not be empty."
            )

        # Step 1: Load the previously persisted model.
        loaded_model = ModelPersistenceService.load()

        if loaded_model.get("status") != "loaded":
            raise ValueError(
                "The persisted anomaly model was not loaded successfully."
            )

        training_metadata = loaded_model.get("training_metadata")

        if not isinstance(training_metadata, dict):
            raise ValueError(
                "Loaded model does not contain valid training metadata."
            )

        # Step 2: Validate the model's training cohort.
        training_as_of_value = training_metadata.get("training_as_of")

        if not isinstance(training_as_of_value, str):
            raise ValueError(
                "Model training metadata does not contain a valid "
                "training_as_of timestamp."
            )

        try:
            training_as_of = datetime.fromisoformat(
                training_as_of_value.replace("Z", "+00:00")
            )
        except ValueError:
            raise ValueError(
                "Model training_as_of must be a valid ISO 8601 timestamp."
            ) from None

        normalized_training_as_of = cls.normalize_as_of(
            training_as_of
        )

        if normalized_training_as_of != normalized_as_of:
            raise ValueError(
                "Model training_as_of does not match the requested "
                "evaluation as_of timestamp."
            )

        if (
            training_metadata.get("feature_pipeline_version")
            != feature_pipeline_version
        ):
            raise ValueError(
                "Model feature pipeline version does not match "
                "the requested evaluation version."
            )

        # Step 3: Build the dataset separately to preserve
        # customer exclusion details in the batch result.
        dataset = AnomalyDatasetService.build_dataset(
            db=db,
            as_of=normalized_as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        excluded_records = list(dataset["excluded"])

        # Step 4: Adapt the loaded artifact to the existing
        # AnomalyScoringService input interface.
        scoring_input = {
            "pipeline": loaded_model["pipeline"],
            "metadata": training_metadata,
        }

        scoring_result = AnomalyScoringService.generate_scores(
            db=db,
            training_result=scoring_input,
            as_of=normalized_as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        # Step 5: Rank customers using the existing ranking service.
        ranking_result = AnomalyRankingService.rank_customers(
            scoring_result=scoring_result,
        )

        # Step 6: Validate batch record consistency.
        records_read = dataset["records_read"]
        scored_records = len(scoring_result["scores"])
        excluded_count = len(excluded_records)

        if records_read != scored_records + excluded_count:
            raise ValueError(
                "Batch record counts are inconsistent: "
                "records_read must equal scored_records "
                "plus excluded_records."
            )

        # Step 7: Build evaluation metadata.
        metadata = {
            **ranking_result["metadata"],
            "evaluation_method": "isolation_forest",
            "training_as_of": normalized_training_as_of.isoformat(),
            "evaluation_as_of": normalized_as_of.isoformat(),
            "same_training_and_evaluation_cohort": True,
            "records_read": records_read,
            "scored_records": scored_records,
            "excluded_records": excluded_count,
            "training_records": training_metadata.get(
                "training_records"
            ),
            "model_training_status": training_metadata.get(
                "training_status"
            ),
            "batch_status": "completed",
        }

        return {
            "ranking": ranking_result["ranking"],
            "scores": scoring_result["scores"],
            "excluded": excluded_records,
            "metadata": metadata,
            "dataset_summary": dataset["summary"],
        }

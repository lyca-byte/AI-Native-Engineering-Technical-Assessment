
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer_feature import CustomerFeature
from app.anomaly_detection.feature_preparation_service import (
    FeaturePreparationService,
    MODEL_FEATURE_COLUMNS,
    EXCLUDED_FEATURES,
)


FEATURE_PIPELINE_VERSION = "feature_pipeline_v1.0"


class AnomalyDatasetService:
    """Load and prepare customer snapshots for anomaly detection."""

    @staticmethod
    def normalize_as_of(as_of: datetime) -> datetime:
        if not isinstance(as_of, datetime):
            raise TypeError("as_of must be a datetime object.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware.")

        return as_of.astimezone(timezone.utc)

    @classmethod
    def load_feature_snapshots(
        cls,
        db: Session,
        as_of: datetime,
        feature_pipeline_version: str = FEATURE_PIPELINE_VERSION,
    ) -> list[dict[str, Any]]:
        """
        Load feature snapshots matching the requested timestamp
        and feature pipeline version.
        """

        normalized_as_of = cls.normalize_as_of(as_of)

        if not feature_pipeline_version:
            raise ValueError(
                "Feature pipeline version must not be empty."
            )

        statement = (
            select(CustomerFeature)
            .where(
                CustomerFeature.as_of == normalized_as_of,
                CustomerFeature.feature_pipeline_version
                == feature_pipeline_version,
            )
            .order_by(CustomerFeature.customer_id.asc())
        )

        snapshots = db.scalars(statement).all()

        results = []

        for snapshot in snapshots:
            if not isinstance(snapshot.features, dict):
                raise ValueError(
                    f"Invalid features for customer {snapshot.customer_id}."
                )

            if not isinstance(snapshot.feature_status, dict):
                raise ValueError(
                    f"Invalid feature statuses for customer "
                    f"{snapshot.customer_id}."
                )

            results.append(
                {
                    "customer_id": snapshot.customer_id,
                    "features": snapshot.features,
                    "feature_status": snapshot.feature_status,
                }
            )

        return results

    @classmethod
    def build_dataset(
        cls,
        db: Session,
        as_of: datetime,
        feature_pipeline_version: str = FEATURE_PIPELINE_VERSION,
    ) -> dict[str, Any]:
        """Build eligible and excluded anomaly detection datasets."""

        normalized_as_of = cls.normalize_as_of(as_of)

        snapshots = cls.load_feature_snapshots(
            db=db,
            as_of=normalized_as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        if not snapshots:
            raise ValueError(
                "No feature snapshots found for the requested "
                "as_of timestamp and pipeline version."
            )

        preparation_result = (
            FeaturePreparationService.prepare_feature_dataset(
                snapshots
            )
        )

        eligible_dataframe = preparation_result["eligible"]

        feature_matrix = (
            FeaturePreparationService.create_feature_matrix(
                eligible_dataframe
            )
        )

        return {
            "as_of": normalized_as_of,
            "feature_pipeline_version": feature_pipeline_version,
            "records_read": len(snapshots),
            "eligible": eligible_dataframe,
            "excluded": preparation_result["excluded"],
            "feature_matrix": feature_matrix,
            "model_feature_columns": list(MODEL_FEATURE_COLUMNS),
            "excluded_features": sorted(EXCLUDED_FEATURES),
            "summary": preparation_result["summary"],
        }

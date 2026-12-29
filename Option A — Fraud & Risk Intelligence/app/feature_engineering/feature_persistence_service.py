
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.feature_engineering.feature_aggregation_service import (
    FeatureAggregationService,
)
from app.models import CustomerFeature, CustomerProfile


class FeaturePersistenceService:
    """Persist aggregated customer features into the database."""

    @staticmethod
    def normalize_as_of(as_of):
        """Validate and normalize as_of to UTC."""

        if not isinstance(as_of, datetime):
            raise TypeError("as_of must be a datetime object.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware.")

        return as_of.astimezone(timezone.utc)

    @staticmethod
    def normalize_json_value(value):
        """Convert values into JSON-compatible representations."""

        if isinstance(value, Decimal):
            return float(value)

        if isinstance(value, datetime):
            return value.isoformat()

        if isinstance(value, dict):
            return {
                key: FeaturePersistenceService.normalize_json_value(item)
                for key, item in value.items()
            }

        if isinstance(value, (list, tuple)):
            return [
                FeaturePersistenceService.normalize_json_value(item)
                for item in value
            ]

        return value

    @classmethod
    def persist_features(
        cls,
        db: Session,
        feature_result: dict,
    ):
        """
        Insert or update one customer feature snapshot.

        Snapshot identity:
        customer_id + as_of + feature_pipeline_version.
        """

        customer_id = feature_result.get("customer_id")
        pipeline_version = feature_result.get(
            "feature_pipeline_version"
        )

        if not customer_id:
            raise ValueError("customer_id is required.")

        if not pipeline_version:
            raise ValueError("feature_pipeline_version is required.")

        as_of = cls.normalize_as_of(feature_result.get("as_of"))

        features = feature_result.get("features")
        feature_status = feature_result.get("feature_status")

        if not isinstance(features, dict):
            raise ValueError("features must be a dictionary.")

        if not isinstance(feature_status, dict):
            raise ValueError("feature_status must be a dictionary.")

        expected_features = set(
            FeatureAggregationService.FEATURE_NAMES
        )

        if set(features) != expected_features:
            raise ValueError(
                "Feature result does not contain exactly the "
                "eight required features."
            )

        if set(feature_status) != expected_features:
            raise ValueError(
                "Feature status does not contain exactly the "
                "eight required feature statuses."
            )

        try:
            customer = db.get(CustomerProfile, customer_id)

            if customer is None:
                raise ValueError(
                    f"Customer not found: {customer_id}"
                )

            # Prepare JSON-compatible feature values.
            normalized_features = cls.normalize_json_value(features)
            normalized_status = cls.normalize_json_value(feature_status)

            # Search for an existing snapshot.
            statement = select(CustomerFeature).where(
                CustomerFeature.customer_id == customer_id,
                CustomerFeature.as_of == as_of,
                CustomerFeature.feature_pipeline_version
                == pipeline_version,
            )

            existing_snapshot = db.scalar(statement)

            current_time = datetime.now(timezone.utc)

            if existing_snapshot is None:
                snapshot = CustomerFeature(
                    customer_id=customer_id,
                    as_of=as_of,
                    feature_pipeline_version=pipeline_version,
                    features=normalized_features,
                    feature_status=normalized_status,
                    created_at=current_time,
                    updated_at=current_time,
                )

                db.add(snapshot)
                action = "inserted"

            else:
                existing_snapshot.features = normalized_features
                existing_snapshot.feature_status = normalized_status
                existing_snapshot.updated_at = current_time

                snapshot = existing_snapshot
                action = "updated"

            db.commit()
            db.refresh(snapshot)

            return {
                "id": snapshot.id,
                "customer_id": snapshot.customer_id,
                "as_of": snapshot.as_of,
                "feature_pipeline_version": (
                    snapshot.feature_pipeline_version
                ),
                "features": snapshot.features,
                "feature_status": snapshot.feature_status,
                "action": action,
            }

        except Exception:
            db.rollback()
            raise

    @classmethod
    def calculate_and_persist(
        cls,
        db: Session,
        customer_id: str,
        context: dict,
    ):
        """
        Calculate all features and persist the resulting snapshot.
        """

        feature_result = (
            FeatureAggregationService.calculate_features(
                db,
                customer_id,
                context,
            )
        )

        return cls.persist_features(db, feature_result)

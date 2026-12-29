
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer_feature import CustomerFeature

from app.risk_scoring.rule_evaluation_service import (
    evaluate_rules,
)
from app.risk_scoring.risk_score_aggregation_service import (
    RiskScoreAggregationService,
)

from app.risk_scoring.transaction_spike_rule import (
    TransactionSpikeRule,
)
from app.risk_scoring.failed_login_rule import (
    FailedLoginRule,
)
from app.risk_scoring.new_device_rule import (
    NewDeviceRule,
)
from app.risk_scoring.unusual_transaction_amount_rule import (
    UnusualTransactionAmountRule,
)
from app.risk_scoring.shared_device_rule import (
    SharedDeviceRule,
)


FEATURE_PIPELINE_VERSION = "feature_pipeline_v1.0"
RISK_METHOD_VERSION = "rules_v1.0"

RULE_SERVICES = [
    TransactionSpikeRule,
    FailedLoginRule,
    NewDeviceRule,
    UnusualTransactionAmountRule,
    SharedDeviceRule,
]


class RuleBasedBatchService:
    """
    Evaluate all available customer feature snapshots using
    the existing rule-based risk scoring pipeline.

    This service does not persist risk scores or modify
    feature snapshots.
    """

    @staticmethod
    def normalize_as_of(as_of: datetime) -> datetime:
        """Validate and normalize an external as_of timestamp to UTC."""

        if not isinstance(as_of, datetime):
            raise TypeError("as_of must be a datetime object.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware.")

        return as_of.astimezone(timezone.utc)

    @staticmethod
    def normalize_database_datetime(value: datetime) -> datetime:
        """
        Restore UTC timezone information for timestamps read from SQLite.

        SQLite may return timezone-aware columns as naive datetime objects.
        RiskLens interprets these stored timestamps as UTC.
        """

        if not isinstance(value, datetime):
            raise TypeError(
                "Database timestamp must be a datetime object."
            )

        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def load_feature_snapshots(
        cls,
        db: Session,
        as_of: datetime,
        feature_pipeline_version: str = FEATURE_PIPELINE_VERSION,
    ) -> list[dict[str, Any]]:
        """Load snapshots matching the requested timestamp and version."""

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
                    f"Invalid features for customer "
                    f"{snapshot.customer_id}."
                )

            if not isinstance(snapshot.feature_status, dict):
                raise ValueError(
                    f"Invalid feature statuses for customer "
                    f"{snapshot.customer_id}."
                )

            snapshot_as_of = cls.normalize_database_datetime(
                snapshot.as_of
            )

            if snapshot_as_of != normalized_as_of:
                raise ValueError(
                    f"Snapshot timestamp mismatch for customer "
                    f"{snapshot.customer_id}."
                )

            results.append(
                {
                    "customer_id": snapshot.customer_id,
                    "as_of": snapshot_as_of,
                    "features": snapshot.features,
                    "feature_status": snapshot.feature_status,
                }
            )

        if not results:
            raise ValueError(
                "No feature snapshots found for the requested "
                "as_of timestamp and pipeline version."
            )

        customer_ids = [
            snapshot["customer_id"]
            for snapshot in results
        ]

        if len(customer_ids) != len(set(customer_ids)):
            raise ValueError(
                "Duplicate customer snapshots were found."
            )

        return results

    @classmethod
    def evaluate_batch(
        cls,
        db: Session,
        as_of: datetime,
        feature_pipeline_version: str = FEATURE_PIPELINE_VERSION,
    ) -> dict[str, Any]:
        """
        Evaluate all matching customer snapshots with five risk rules.

        Returns one aggregated risk result per customer.
        """

        normalized_as_of = cls.normalize_as_of(as_of)

        snapshots = cls.load_feature_snapshots(
            db=db,
            as_of=normalized_as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        results = []

        for snapshot in snapshots:
            customer_id = snapshot["customer_id"]

            evaluation_snapshot = {
                "customer_id": customer_id,
                "as_of": snapshot["as_of"],
                "features": snapshot["features"],
                "feature_status": snapshot["feature_status"],
            }

            evaluation_result = evaluate_rules(
                db=db,
                customer_id=customer_id,
                feature_snapshot=evaluation_snapshot,
                as_of=normalized_as_of,
                rule_services=RULE_SERVICES,
            )

            risk_result = RiskScoreAggregationService.aggregate(
                evaluation_result
            )

            results.append(risk_result)

        results.sort(
            key=lambda result: result["customer_id"]
        )
        return {
            "results": results,
            "metadata": {
                "feature_pipeline_version": feature_pipeline_version,
                "method_version": RISK_METHOD_VERSION,
                "as_of": normalized_as_of.isoformat(),
                "processed_records": len(results),
                "rules_per_customer": len(RULE_SERVICES),
                "total_rule_evaluations": (
                    len(results) * len(RULE_SERVICES)
                ),
                "evaluation_status": "completed",
            },
        }

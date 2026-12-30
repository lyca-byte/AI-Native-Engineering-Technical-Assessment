
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer_profile import CustomerProfile
from app.models.customer_feature import CustomerFeature

from app.evaluation.rule_based_batch_service import (
    RuleBasedBatchService,
)
from app.evaluation.anomaly_based_batch_service import (
    AnomalyBasedBatchService,
)


class RiskAPIService:
    """
    Read-only API service for retrieving customer risk assessments.

    Uses existing Rule-Based and Isolation Forest batch services.
    Does not train models or persist new risk scores.
    """

    @staticmethod
    def normalize_database_datetime(value: datetime) -> datetime:
        """Normalize SQLite naive datetime values as UTC."""

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @staticmethod
    def build_rule_based_response(
        rule_result: dict[str, Any],
        customer_id: str,
        as_of: datetime,
    ) -> dict[str, Any]:
        """Build a schema-compatible Rule-Based response."""

        return {
            "customer_id": customer_id,
            "risk_score": rule_result["risk_score"],
            "risk_category": rule_result["risk_category"],
            "triggered_rules": rule_result["triggered_rules"],
            "reason_codes": rule_result["reason_codes"],
            "insufficient_evidence_rules": (
                rule_result["insufficient_evidence_rules"]
            ),
            "evidence": rule_result["evidence"],
            "method_version": rule_result["method_version"],
            "as_of": as_of,
            "is_probability": False,
        }

    @staticmethod
    def build_anomaly_response(
        anomaly_data: dict[str, Any],
        customer_id: str,
        as_of: datetime,
    ) -> dict[str, Any]:
        """Build a schema-compatible Isolation Forest response."""

        return {
            "customer_id": customer_id,
            "anomaly_score": float(anomaly_data["anomaly_score"]),
            "anomaly_rank": int(anomaly_data["anomaly_rank"]),
            "is_anomaly": bool(anomaly_data["is_anomaly"]),
            "model_version": anomaly_data["model_version"],
            "as_of": as_of,
            "is_probability": False,
        }

    @staticmethod
    def get_customer_risk(
        db: Session,
        customer_id: str,
    ) -> dict[str, Any] | None:
        """
        Retrieve Rule-Based and Isolation Forest results for one customer.

        Returns None if the customer does not exist.
        """

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            return None

        snapshot_statement = (
            select(CustomerFeature)
            .where(CustomerFeature.customer_id == customer_id)
            .order_by(
                CustomerFeature.as_of.desc(),
                CustomerFeature.feature_pipeline_version.asc(),
            )
            .limit(1)
        )

        customer_snapshot = db.scalars(snapshot_statement).first()

        if customer_snapshot is None:
            return {
                "customer_id": customer_id,
                "as_of": None,
                "feature_pipeline_version": None,
                "rule_based": None,
                "isolation_forest": None,
                "status": "insufficient_data",
                "message": (
                    "No feature snapshot is available for this customer."
                ),
            }

        as_of = RiskAPIService.normalize_database_datetime(
            customer_snapshot.as_of
        )

        feature_pipeline_version = (
            customer_snapshot.feature_pipeline_version
        )

        rule_batch = RuleBasedBatchService.evaluate_batch(
            db=db,
            as_of=as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        anomaly_batch = AnomalyBasedBatchService.evaluate_batch(
            db=db,
            as_of=as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        rule_result = next(
            (
                result
                for result in rule_batch["results"]
                if result["customer_id"] == customer_id
            ),
            None,
        )

        anomaly_result = anomaly_batch["ranking"].loc[
            anomaly_batch["ranking"]["customer_id"] == customer_id
        ]

        if anomaly_result.empty:
            anomaly_data = None
        else:
            anomaly_data = anomaly_result.iloc[0].to_dict()

        rule_response = (
            RiskAPIService.build_rule_based_response(
                rule_result=rule_result,
                customer_id=customer_id,
                as_of=as_of,
            )
            if rule_result is not None
            else None
        )

        anomaly_response = (
            RiskAPIService.build_anomaly_response(
                anomaly_data=anomaly_data,
                customer_id=customer_id,
                as_of=as_of,
            )
            if anomaly_data is not None
            else None
        )

        metadata = {
            "rule_based_status": (
                rule_batch["metadata"]["evaluation_status"]
            ),
            "anomaly_status": (
                anomaly_batch["metadata"]["batch_status"]
            ),
            "same_training_and_evaluation_cohort": (
                anomaly_batch["metadata"][
                    "same_training_and_evaluation_cohort"
                ]
            ),
            "training_as_of": (
                anomaly_batch["metadata"]["training_as_of"]
            ),
        }

        if rule_response is None or anomaly_response is None:
            return {
                "customer_id": customer_id,
                "as_of": as_of,
                "feature_pipeline_version": feature_pipeline_version,
                "rule_based": rule_response,
                "isolation_forest": anomaly_response,
                "metadata": metadata,
                "status": "incomplete",
                "message": (
                    "One or more risk assessment methods did not "
                    "produce a result for this customer."
                ),
            }

        return {
            "customer_id": customer_id,
            "as_of": as_of,
            "feature_pipeline_version": feature_pipeline_version,
            "rule_based": rule_response,
            "isolation_forest": anomaly_response,
            "metadata": metadata,
            "status": "completed",
            "message": None,
        }

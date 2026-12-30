
from datetime import datetime, timezone
from math import isfinite
from typing import Any, Literal

import pandas as pd
from sqlalchemy.orm import Session

from app.api.risk_api_service import RiskAPIService
from app.evaluation.anomaly_based_batch_service import (
    AnomalyBasedBatchService,
)
from app.evaluation.rule_based_batch_service import (
    RuleBasedBatchService,
)
from app.models.customer_feature import CustomerFeature
from app.models.customer_profile import CustomerProfile
from app.models.investigation_review import InvestigationReview
from app.schemas.risk import (
    ExcludedReviewQueueCustomerSchema,
    ReviewQueueItemSchema,
    ReviewQueueResponse,
)


class ReviewQueueAPIService:
    """
    Build the investigation review queue using one selected
    risk assessment method.

    Supported methods:
    - rule_based
    - isolation_forest

    This service does not train models, recalculate features,
    or persist risk assessment results.
    """

    SUPPORTED_METHODS = {
        "rule_based",
        "isolation_forest",
    }

    @staticmethod
    def normalize_database_datetime(value: datetime) -> datetime:
        """Normalize a database datetime to timezone-aware UTC."""

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @staticmethod
    def parse_as_of(value: Any) -> datetime:
        """Parse an ISO timestamp and normalize it to UTC."""

        if isinstance(value, datetime):
            return RiskAPIService.normalize_database_datetime(value)

        if not isinstance(value, str):
            raise ValueError(
                "The batch result does not contain a valid as_of timestamp."
            )

        try:
            parsed_value = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            raise ValueError(
                "The batch as_of timestamp is not valid ISO 8601."
            ) from None

        return RiskAPIService.normalize_database_datetime(
            parsed_value
        )

    @staticmethod
    def get_latest_feature_snapshot(
        db: Session,
    ) -> CustomerFeature:
        """
        Retrieve the latest available feature snapshot.

        The selected snapshot determines the evaluation
        timestamp and feature pipeline version.
        """

        snapshot = (
            db.query(CustomerFeature)
            .order_by(
                CustomerFeature.as_of.desc(),
                CustomerFeature.feature_pipeline_version.asc(),
            )
            .first()
        )

        if snapshot is None:
            raise ValueError(
                "No feature snapshots are available for the review queue."
            )

        return snapshot

    @staticmethod
    def load_customer_profiles(
        db: Session,
        customer_ids: list[str],
    ) -> dict[str, CustomerProfile]:
        """Load customer profiles for the selected queue records."""

        if not customer_ids:
            return {}

        customers = (
            db.query(CustomerProfile)
            .filter(
                CustomerProfile.customer_id.in_(customer_ids)
            )
            .all()
        )

        customer_map = {
            customer.customer_id: customer
            for customer in customers
        }

        missing_customer_ids = (
            set(customer_ids) - set(customer_map)
        )

        if missing_customer_ids:
            raise ValueError(
                "Risk assessment results contain customer IDs "
                "without matching customer profiles: "
                f"{sorted(missing_customer_ids)}."
            )

        return customer_map

    @staticmethod
    def load_latest_investigation_statuses(
        db: Session,
        customer_ids: list[str],
    ) -> dict[str, str]:
        """
        Retrieve the latest investigation outcome for each customer.

        Customers without an investigation review receive
        the default status 'pending'.
        """

        if not customer_ids:
            return {}

        reviews = (
            db.query(InvestigationReview)
            .filter(
                InvestigationReview.customer_id.in_(customer_ids)
            )
            .order_by(
                InvestigationReview.customer_id.asc(),
                InvestigationReview.review_timestamp.desc(),
                InvestigationReview.review_id.asc(),
            )
            .all()
        )

        latest_statuses: dict[str, str] = {}

        for review in reviews:
            latest_statuses.setdefault(
                review.customer_id,
                review.outcome,
            )

        return latest_statuses

    @classmethod
    def build_rule_based_queue(
        cls,
        db: Session,
        batch_result: dict[str, Any],
        as_of: datetime,
    ) -> ReviewQueueResponse:
        """Build a queue using Rule-Based risk scores."""

        metadata = batch_result.get("metadata")
        results = batch_result.get("results")

        if not isinstance(metadata, dict):
            raise ValueError(
                "Rule-Based batch metadata is missing or invalid."
            )

        if not isinstance(results, list):
            raise ValueError(
                "Rule-Based batch results must be a list."
            )

        if metadata.get("evaluation_status") != "completed":
            raise ValueError(
                "Rule-Based batch evaluation was not completed."
            )

        method_version = metadata.get("method_version")

        if not isinstance(method_version, str) or not method_version:
            raise ValueError(
                "Rule-Based method version is missing."
            )

        if cls.parse_as_of(metadata.get("as_of")) != as_of:
            raise ValueError(
                "Rule-Based batch timestamp does not match "
                "the selected feature snapshot."
            )

        customer_ids = [
            result.get("customer_id")
            for result in results
        ]

        if (
            any(
                not isinstance(customer_id, str) or not customer_id
                for customer_id in customer_ids
            )
            or len(customer_ids) != len(set(customer_ids))
        ):
            raise ValueError(
                "Rule-Based results contain invalid or duplicate "
                "customer IDs."
            )

        # Priority:
        # 1. Higher risk score first.
        # 2. Customer ID ascending for tied scores.
        sorted_results = sorted(
            results,
            key=lambda result: (
                -float(result["risk_score"]),
                result["customer_id"],
            ),
        )

        customer_map = cls.load_customer_profiles(
            db,
            customer_ids,
        )

        latest_statuses = cls.load_latest_investigation_statuses(
            db,
            customer_ids,
        )

        queue_items = []

        for priority_rank, result in enumerate(
            sorted_results,
            start=1,
        ):
            customer_id = result["customer_id"]
            customer = customer_map[customer_id]

            item = ReviewQueueItemSchema.model_validate({
                "customer_id": customer_id,
                "customer_name": customer.full_name,
                "selected_method": "rule_based",
                "priority_rank": priority_rank,
                "risk_score": result["risk_score"],
                "risk_category": result["risk_category"],
                "reason_codes": result.get("reason_codes", []),
                "evidence": result.get("evidence", {}),
                "method_version": method_version,
                "as_of": as_of,
                "investigation_status": latest_statuses.get(
                    customer_id,
                    "pending",
                ),
            })

            queue_items.append(item)

        return ReviewQueueResponse(
            selected_method="rule_based",
            total=len(queue_items),
            as_of=as_of,
            method_version=method_version,
            customers=queue_items,
        )

    @classmethod
    def validate_excluded_customers(
        cls,
        excluded_records: Any,
    ) -> list[ExcludedReviewQueueCustomerSchema]:
        """
        Validate and normalize customers excluded from Isolation Forest.

        Excluded customers do not receive anomaly scores or ranks.
        """

        if not isinstance(excluded_records, list):
            raise ValueError(
                "Isolation Forest excluded records must be a list."
            )

        excluded_customers = []
        seen_customer_ids = set()

        for record in excluded_records:
            if not isinstance(record, dict):
                raise ValueError(
                    "Isolation Forest excluded records contain "
                    "an invalid record."
                )

            customer_id = record.get("customer_id")
            exclusion_reason = record.get("exclusion_reason")
            insufficient_features = record.get(
                "insufficient_features"
            )

            if (
                not isinstance(customer_id, str)
                or not customer_id.strip()
            ):
                raise ValueError(
                    "Excluded records contain an invalid customer ID."
                )

            if customer_id in seen_customer_ids:
                raise ValueError(
                    "Excluded records contain duplicate customer IDs: "
                    f"{customer_id}."
                )

            if (
                not isinstance(exclusion_reason, str)
                or not exclusion_reason.strip()
            ):
                raise ValueError(
                    f"Exclusion reason is missing for {customer_id}."
                )

            if (
                not isinstance(insufficient_features, list)
                or not insufficient_features
                or any(
                    not isinstance(feature, str) or not feature.strip()
                    for feature in insufficient_features
                )
                or len(insufficient_features)
                != len(set(insufficient_features))
            ):
                raise ValueError(
                    "Invalid insufficient_features for "
                    f"customer {customer_id}."
                )

            seen_customer_ids.add(customer_id)

            excluded_customers.append(
                ExcludedReviewQueueCustomerSchema(
                    customer_id=customer_id,
                    exclusion_reason=exclusion_reason,
                    insufficient_features=insufficient_features,
                )
            )

        return sorted(
            excluded_customers,
            key=lambda customer: customer.customer_id,
        )

    @classmethod
    def build_anomaly_queue(
        cls,
        db: Session,
        batch_result: dict[str, Any],
        as_of: datetime,
    ) -> ReviewQueueResponse:
        """Build a queue using Isolation Forest anomaly rankings."""

        metadata = batch_result.get("metadata")
        ranking = batch_result.get("ranking")

        if not isinstance(metadata, dict):
            raise ValueError(
                "Isolation Forest batch metadata is missing or invalid."
            )

        if not isinstance(ranking, pd.DataFrame):
            raise ValueError(
                "Isolation Forest ranking must be a pandas DataFrame."
            )

        if metadata.get("batch_status") != "completed":
            raise ValueError(
                "Isolation Forest batch evaluation was not completed."
            )

        if cls.parse_as_of(
            metadata.get("evaluation_as_of")
        ) != as_of:
            raise ValueError(
                "Isolation Forest evaluation timestamp does not match "
                "the selected feature snapshot."
            )

        model_version = metadata.get("model_version")

        if not isinstance(model_version, str) or not model_version:
            raise ValueError(
                "Isolation Forest model version is missing."
            )

        required_columns = {
            "customer_id",
            "anomaly_score",
            "anomaly_rank",
            "is_anomaly",
        }

        missing_columns = required_columns - set(ranking.columns)

        if missing_columns:
            raise ValueError(
                "Isolation Forest ranking is missing required columns: "
                f"{sorted(missing_columns)}."
            )

        excluded_customers = cls.validate_excluded_customers(
            batch_result.get("excluded", [])
        )

        excluded_ids = {
            customer.customer_id
            for customer in excluded_customers
        }

        # Validate ranking customer IDs even when the ranking is empty.
        if (
            ranking["customer_id"].isna().any()
            or ranking["customer_id"].duplicated().any()
        ):
            raise ValueError(
                "Isolation Forest ranking contains invalid or "
                "duplicate customer IDs."
            )

        ranking_customer_ids = ranking["customer_id"].tolist()

        if any(
            not isinstance(customer_id, str) or not customer_id
            for customer_id in ranking_customer_ids
        ):
            raise ValueError(
                "Isolation Forest ranking contains invalid customer IDs."
            )

        ranking_ids = set(ranking_customer_ids)

        overlapping_ids = ranking_ids.intersection(excluded_ids)

        if overlapping_ids:
            raise ValueError(
                "Customers cannot appear in both eligible and excluded "
                "Isolation Forest records: "
                f"{sorted(overlapping_ids)}."
            )

        # Validate batch counts when supplied by the batch service.
        expected_counts = {
            "records_read": len(ranking) + len(excluded_customers),
            "scored_records": len(ranking),
            "excluded_records": len(excluded_customers),
        }

        for field, actual_count in expected_counts.items():
            reported_count = metadata.get(field)

            if reported_count is not None:
                if (
                    isinstance(reported_count, bool)
                    or not isinstance(reported_count, int)
                    or reported_count != actual_count
                ):
                    raise ValueError(
                        "Isolation Forest batch metadata count "
                        f"'{field}' does not match its records."
                    )

        # An empty ranking is valid when every customer was excluded.
        # The completed batch and exclusion details remain visible.
        if ranking.empty and not excluded_customers:
            raise ValueError(
                "Isolation Forest batch contains neither eligible "
                "nor excluded customers."
            )

        # The ranking service already sorts by anomaly score
        # descending and customer ID ascending.
        # Sort by its assigned rank to preserve that priority.
        sorted_ranking = ranking.sort_values(
            by=["anomaly_rank", "customer_id"],
            ascending=[True, True],
            kind="mergesort",
        )

        customer_ids = sorted_ranking[
            "customer_id"
        ].tolist()

        customer_map = cls.load_customer_profiles(
            db,
            customer_ids,
        )

        latest_statuses = cls.load_latest_investigation_statuses(
            db,
            customer_ids,
        )

        queue_items = []

        for row in sorted_ranking.to_dict(orient="records"):
            customer_id = row["customer_id"]
            customer = customer_map[customer_id]

            anomaly_score = row["anomaly_score"]
            anomaly_rank = row["anomaly_rank"]
            is_anomaly = row["is_anomaly"]

            if (
                isinstance(anomaly_score, bool)
                or not isinstance(anomaly_score, (int, float))
                or not isfinite(float(anomaly_score))
            ):
                raise ValueError(
                    f"Invalid anomaly score for customer {customer_id}."
                )

            if (
                isinstance(anomaly_rank, bool)
                or not isinstance(anomaly_rank, int)
                or anomaly_rank < 1
            ):
                raise ValueError(
                    f"Invalid anomaly rank for customer {customer_id}."
                )

            if not isinstance(is_anomaly, bool):
                raise ValueError(
                    f"Invalid anomaly classification for customer "
                    f"{customer_id}."
                )

            item = ReviewQueueItemSchema.model_validate({
                "customer_id": customer_id,
                "customer_name": customer.full_name,
                "selected_method": "isolation_forest",
                "priority_rank": anomaly_rank,
                "anomaly_score": float(anomaly_score),
                "anomaly_rank": anomaly_rank,
                "is_anomaly": is_anomaly,
                # Isolation Forest does not produce rule reason codes
                # or per-customer rule evidence.
                "reason_codes": [],
                "evidence": {},
                "method_version": model_version,
                "as_of": as_of,
                "investigation_status": latest_statuses.get(
                    customer_id,
                    "pending",
                ),
            })

            queue_items.append(item)

        return ReviewQueueResponse(
            selected_method="isolation_forest",
            total=len(queue_items),
            as_of=as_of,
            method_version=model_version,
            customers=queue_items,
            excluded_total=len(excluded_customers),
            excluded_customers=excluded_customers,
        )

    @classmethod
    def get_review_queue(
        cls,
        db: Session,
        selected_method: Literal[
            "rule_based",
            "isolation_forest",
        ] = "rule_based",
    ) -> ReviewQueueResponse:
        """
        Generate the investigation queue using the selected method.

        Only one scoring method is executed per request.
        """

        if selected_method not in cls.SUPPORTED_METHODS:
            raise ValueError(
                "Unsupported review queue method. "
                "Use 'rule_based' or 'isolation_forest'."
            )

        snapshot = cls.get_latest_feature_snapshot(db)

        as_of = cls.normalize_database_datetime(
            snapshot.as_of
        )

        feature_pipeline_version = (
            snapshot.feature_pipeline_version
        )

        if selected_method == "rule_based":
            batch_result = RuleBasedBatchService.evaluate_batch(
                db=db,
                as_of=as_of,
                feature_pipeline_version=feature_pipeline_version,
            )

            return cls.build_rule_based_queue(
                db=db,
                batch_result=batch_result,
                as_of=as_of,
            )

        batch_result = AnomalyBasedBatchService.evaluate_batch(
            db=db,
            as_of=as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        return cls.build_anomaly_queue(
            db=db,
            batch_result=batch_result,
            as_of=as_of,
        )


from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.reviewed_outcome import ReviewedOutcome


class ReviewedOutcomeEvaluationService:
    """
    Compare method comparison results against reviewed outcomes.

    Reviewed outcomes are used exclusively for retrospective
    evaluation. They are not used to train models or calculate
    risk scores.

    Customers are separated into:
    - confirmed_fraud
    - confirmed_legitimate
    - inconclusive
    - unreviewed
    """

    VALID_OUTCOMES = {
        "confirmed_fraud",
        "confirmed_legitimate",
        "inconclusive",
    }

    REQUIRED_COMPARISON_COLUMNS = {
        "customer_id",
        "rule_rank",
        "anomaly_rank",
        "risk_score",
        "anomaly_score",
        "is_anomaly",
    }

    @staticmethod
    def normalize_as_of(value: Any) -> datetime:
        """Validate and normalize evaluation timestamp to UTC."""

        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )
            except ValueError:
                raise ValueError(
                    "Evaluation as_of must be a valid ISO timestamp."
                ) from None

        if not isinstance(value, datetime):
            raise TypeError(
                "Evaluation as_of must be a datetime or ISO timestamp."
            )

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Evaluation as_of must be timezone-aware."
            )

        return value.astimezone(timezone.utc)

    @staticmethod
    def normalize_database_datetime(
        value: datetime,
    ) -> datetime:
        """
        Normalize database timestamps to UTC.

        SQLite may return timezone-aware database columns
        as naive datetime objects. RiskLens interprets these
        stored timestamps as UTC.
        """

        if not isinstance(value, datetime):
            raise TypeError(
                "Review timestamp must be a datetime object."
            )

        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def load_reviewed_outcomes(
        cls,
        db: Session,
        evaluation_as_of: datetime,
    ) -> list[dict[str, Any]]:
        """Load and validate reviewed outcomes from the database."""

        normalized_as_of = cls.normalize_as_of(
            evaluation_as_of
        )

        statement = (
            select(ReviewedOutcome)
            .order_by(
                ReviewedOutcome.customer_id.asc(),
                ReviewedOutcome.review_timestamp.asc(),
            )
        )

        reviews = db.scalars(statement).all()

        results = []
        review_ids = set()
        customer_ids = set()

        for review in reviews:
            if not review.review_id:
                raise ValueError(
                    "Reviewed outcome contains an empty review_id."
                )

            if review.review_id in review_ids:
                raise ValueError(
                    f"Duplicate review_id found: {review.review_id}."
                )

            review_ids.add(review.review_id)

            if not review.customer_id:
                raise ValueError(
                    f"Review {review.review_id} has an empty customer_id."
                )

            if review.customer_id in customer_ids:
                raise ValueError(
                    "Multiple reviewed outcomes found for customer "
                    f"{review.customer_id}. A single evaluation label "
                    "per customer is required."
                )

            customer_ids.add(review.customer_id)

            if review.outcome not in cls.VALID_OUTCOMES:
                raise ValueError(
                    f"Unknown review outcome '{review.outcome}' "
                    f"for review {review.review_id}."
                )

            review_timestamp = cls.normalize_database_datetime(
                review.review_timestamp
            )

            if review_timestamp <= normalized_as_of:
                raise ValueError(
                    f"Review {review.review_id} must occur after "
                    "the evaluation as_of timestamp."
                )

            results.append(
                {
                    "review_id": review.review_id,
                    "customer_id": review.customer_id,
                    "review_timestamp": review_timestamp,
                    "outcome": review.outcome,
                }
            )

        return results

    @classmethod
    def validate_comparison_result(
        cls,
        comparison_result: dict[str, Any],
    ) -> tuple[pd.DataFrame, datetime]:
        """Validate method comparison output."""

        if not isinstance(comparison_result, dict):
            raise TypeError(
                "Method comparison result must be a dictionary."
            )

        metadata = comparison_result.get("metadata")

        if not isinstance(metadata, dict):
            raise ValueError(
                "Method comparison metadata must be a dictionary."
            )

        if metadata.get("comparison_status") != "completed":
            raise ValueError(
                "Method comparison must be completed."
            )

        evaluation_as_of = cls.normalize_as_of(
            metadata.get("evaluation_as_of")
        )

        comparison = comparison_result.get("comparison")

        if not isinstance(comparison, pd.DataFrame):
            raise TypeError(
                "Method comparison must contain a pandas DataFrame."
            )

        if comparison.empty:
            raise ValueError(
                "Method comparison result must not be empty."
            )

        missing_columns = (
            cls.REQUIRED_COMPARISON_COLUMNS
            - set(comparison.columns)
        )

        if missing_columns:
            raise ValueError(
                "Method comparison is missing columns: "
                f"{sorted(missing_columns)}."
            )

        comparison = comparison.copy()

        if comparison["customer_id"].isna().any():
            raise ValueError(
                "Comparison customer IDs must not be missing."
            )

        if comparison["customer_id"].duplicated().any():
            raise ValueError(
                "Comparison customer IDs must be unique."
            )

        if not comparison["is_anomaly"].map(
            lambda value: isinstance(value, (bool,))
            or type(value).__name__ == "bool_"
        ).all():
            raise ValueError(
                "Comparison anomaly labels must be boolean."
            )

        return comparison, evaluation_as_of

    @classmethod
    def evaluate(
        cls,
        db: Session,
        comparison_result: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Join method comparison results with reviewed outcomes.

        Unreviewed customers are preserved and never assumed
        to be legitimate.
        """

        comparison, evaluation_as_of = (
            cls.validate_comparison_result(
                comparison_result
            )
        )

        reviewed_records = cls.load_reviewed_outcomes(
            db=db,
            evaluation_as_of=evaluation_as_of,
        )

        reviewed_dataframe = pd.DataFrame(
            reviewed_records,
            columns=[
                "review_id",
                "customer_id",
                "review_timestamp",
                "outcome",
            ],
        )

        comparison = comparison.merge(
            reviewed_dataframe,
            on="customer_id",
            how="left",
            validate="one_to_one",
            indicator=True,
        )

        comparison["review_status"] = comparison[
            "_merge"
        ].map(
            {
                "both": "reviewed",
                "left_only": "unreviewed",
            }
        )

        comparison = comparison.drop(
            columns=["_merge"]
        )

        comparison["outcome_group"] = comparison[
            "outcome"
        ].fillna("unreviewed")

        confirmed_fraud = comparison[
            comparison["outcome_group"] == "confirmed_fraud"
        ].copy()

        confirmed_legitimate = comparison[
            comparison["outcome_group"] == "confirmed_legitimate"
        ].copy()

        inconclusive = comparison[
            comparison["outcome_group"] == "inconclusive"
        ].copy()

        unreviewed = comparison[
            comparison["outcome_group"] == "unreviewed"
        ].copy()

        reviewed_count = len(reviewed_records)

        if reviewed_count != (
            len(confirmed_fraud)
            + len(confirmed_legitimate)
            + len(inconclusive)
        ):
            raise ValueError(
                "Reviewed outcome counts are inconsistent."
            )

        if len(comparison) != (
            len(confirmed_fraud)
            + len(confirmed_legitimate)
            + len(inconclusive)
            + len(unreviewed)
        ):
            raise ValueError(
                "Evaluation customer counts are inconsistent."
            )

        metadata = {
            "evaluation_as_of": evaluation_as_of.isoformat(),
            "total_customers": len(comparison),
            "reviewed_customers": reviewed_count,
            "confirmed_fraud_count": len(confirmed_fraud),
            "confirmed_legitimate_count": len(
                confirmed_legitimate
            ),
            "inconclusive_count": len(inconclusive),
            "unreviewed_count": len(unreviewed),
            "binary_labeled_count": (
                len(confirmed_fraud)
                + len(confirmed_legitimate)
            ),
            "review_coverage": (
                reviewed_count / len(comparison)
                if len(comparison)
                else 0.0
            ),
            "evaluation_status": "completed",
            "labels_used_for_training": False,
        }

        return {
            "results": comparison,
            "confirmed_fraud": confirmed_fraud,
            "confirmed_legitimate": confirmed_legitimate,
            "inconclusive": inconclusive,
            "unreviewed": unreviewed,
            "metadata": metadata,
        }

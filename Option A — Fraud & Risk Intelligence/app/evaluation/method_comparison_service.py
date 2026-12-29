
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd


class MethodComparisonService:
    """
    Compare Rule-Based Risk Scoring and Isolation Forest results.

    The service:
    1. Validates both batch evaluation outputs.
    2. Verifies that both methods use the same evaluation cohort.
    3. Generates deterministic Rule-Based customer rankings.
    4. Combines both methods using customer_id.
    5. Compares top-N customer priorities and their overlap.

    This service does not train models or modify scoring results.
    """

    REQUIRED_RULE_FIELDS = {
        "customer_id",
        "risk_score",
        "risk_category",
    }

    REQUIRED_ANOMALY_COLUMNS = {
        "customer_id",
        "anomaly_rank",
        "anomaly_score",
        "is_anomaly",
    }

    @staticmethod
    def normalize_as_of(value: Any) -> pd.Timestamp:
        """Validate and normalize an ISO timestamp to UTC."""

        if not isinstance(value, str):
            raise ValueError(
                "Evaluation as_of must be a valid ISO timestamp."
            )

        try:
            timestamp = pd.Timestamp(value)
        except (TypeError, ValueError):
            raise ValueError(
                "Evaluation as_of must be a valid ISO timestamp."
            ) from None

        if timestamp.tzinfo is None:
            raise ValueError(
                "Evaluation as_of must be timezone-aware."
            )

        return timestamp.tz_convert("UTC")

    @classmethod
    def validate_metadata(
        cls,
        rule_metadata: dict[str, Any],
        anomaly_metadata: dict[str, Any],
    ) -> None:
        """Verify that both methods evaluated the same configuration."""

        if not isinstance(rule_metadata, dict):
            raise ValueError(
                "Rule-Based metadata must be a dictionary."
            )

        if not isinstance(anomaly_metadata, dict):
            raise ValueError(
                "Anomaly-Based metadata must be a dictionary."
            )

        if rule_metadata.get("evaluation_status") != "completed":
            raise ValueError(
                "Rule-Based batch evaluation is not completed."
            )

        if anomaly_metadata.get("batch_status") != "completed":
            raise ValueError(
                "Anomaly-Based batch evaluation is not completed."
            )

        rule_as_of = cls.normalize_as_of(
            rule_metadata.get("as_of")
        )

        anomaly_as_of = cls.normalize_as_of(
            anomaly_metadata.get("evaluation_as_of")
        )

        if rule_as_of != anomaly_as_of:
            raise ValueError(
                "Rule-Based and Anomaly-Based as_of timestamps "
                "do not match."
            )

        rule_feature_version = rule_metadata.get(
            "feature_pipeline_version"
        )

        anomaly_feature_version = anomaly_metadata.get(
            "feature_pipeline_version"
        )

        if (
            not rule_feature_version
            or rule_feature_version != anomaly_feature_version
        ):
            raise ValueError(
                "Rule-Based and Anomaly-Based feature pipeline "
                "versions do not match."
            )

        if (
            anomaly_metadata.get(
                "same_training_and_evaluation_cohort"
            )
            is not True
        ):
            raise ValueError(
                "Anomaly model training and evaluation cohort "
                "must match for this comparison."
            )

    @classmethod
    def prepare_rule_results(
        cls,
        results: list[dict[str, Any]],
    ) -> pd.DataFrame:
        """Validate Rule-Based results and generate customer rankings."""

        if not isinstance(results, list) or not results:
            raise ValueError(
                "Rule-Based results must be a non-empty list."
            )

        for index, result in enumerate(results):
            if not isinstance(result, dict):
                raise ValueError(
                    f"Invalid Rule-Based result at index {index}."
                )

            missing_fields = (
                cls.REQUIRED_RULE_FIELDS - set(result.keys())
            )

            if missing_fields:
                raise ValueError(
                    f"Rule-Based result at index {index} is missing "
                    f"fields: {sorted(missing_fields)}."
                )

        rule_dataframe = pd.DataFrame(results).copy()

        if rule_dataframe["customer_id"].isna().any():
            raise ValueError(
                "Rule-Based customer IDs must not be missing."
            )

        if rule_dataframe["customer_id"].duplicated().any():
            raise ValueError(
                "Rule-Based customer IDs must be unique."
            )

        if not rule_dataframe["risk_category"].map(
            lambda value: isinstance(value, str) and bool(value.strip())
        ).all():
            raise ValueError(
                "Risk categories must contain non-empty strings."
            )

        try:
            risk_scores = pd.to_numeric(
                rule_dataframe["risk_score"],
                errors="raise",
            ).to_numpy(dtype=float)
        except (TypeError, ValueError):
            raise ValueError(
                "Rule-Based risk scores must be numeric."
            ) from None

        if not np.isfinite(risk_scores).all():
            raise ValueError(
                "Rule-Based risk scores must be finite."
            )

        if ((risk_scores < 0) | (risk_scores > 100)).any():
            raise ValueError(
                "Rule-Based risk scores must be between 0 and 100."
            )

        rule_dataframe["risk_score"] = risk_scores

        # Higher risk scores receive higher priority.
        # Customer ID ascending is the deterministic tie-breaker.
        rule_dataframe = rule_dataframe.sort_values(
            by=["risk_score", "customer_id"],
            ascending=[False, True],
            kind="mergesort",
        ).reset_index(drop=True)

        rule_dataframe.insert(
            0,
            "rule_rank",
            range(1, len(rule_dataframe) + 1),
        )

        return rule_dataframe

    @classmethod
    def prepare_anomaly_results(
        cls,
        ranking: pd.DataFrame,
    ) -> pd.DataFrame:
        """Validate the existing Isolation Forest ranking."""

        if not isinstance(ranking, pd.DataFrame):
            raise TypeError(
                "Anomaly ranking must be a pandas DataFrame."
            )

        if ranking.empty:
            raise ValueError(
                "Anomaly ranking must not be empty."
            )

        missing_columns = (
            cls.REQUIRED_ANOMALY_COLUMNS - set(ranking.columns)
        )

        if missing_columns:
            raise ValueError(
                "Anomaly ranking is missing columns: "
                f"{sorted(missing_columns)}."
            )

        anomaly_dataframe = ranking.copy()

        if anomaly_dataframe["customer_id"].isna().any():
            raise ValueError(
                "Anomaly customer IDs must not be missing."
            )

        if anomaly_dataframe["customer_id"].duplicated().any():
            raise ValueError(
                "Anomaly customer IDs must be unique."
            )

        if anomaly_dataframe["is_anomaly"].isna().any():
            raise ValueError(
                "Anomaly labels must not be missing."
            )

        if not anomaly_dataframe["is_anomaly"].map(
            lambda value: isinstance(value, (bool, np.bool_))
        ).all():
            raise ValueError(
                "Anomaly labels must contain boolean values."
            )

        try:
            anomaly_scores = pd.to_numeric(
                anomaly_dataframe["anomaly_score"],
                errors="raise",
            ).to_numpy(dtype=float)

            anomaly_ranks = pd.to_numeric(
                anomaly_dataframe["anomaly_rank"],
                errors="raise",
            ).to_numpy(dtype=float)

        except (TypeError, ValueError):
            raise ValueError(
                "Anomaly scores and ranks must be numeric."
            ) from None

        if not np.isfinite(anomaly_scores).all():
            raise ValueError(
                "Anomaly scores must be finite."
            )

        if (
            not np.isfinite(anomaly_ranks).all()
            or not np.equal(
                anomaly_ranks,
                np.floor(anomaly_ranks),
            ).all()
        ):
            raise ValueError(
                "Anomaly ranks must be finite integers."
            )

        expected_ranks = np.arange(
            1,
            len(anomaly_dataframe) + 1,
        )

        if not np.array_equal(
            np.sort(anomaly_ranks).astype(int),
            expected_ranks,
        ):
            raise ValueError(
                "Anomaly ranks must be sequential and unique."
            )

        anomaly_dataframe["anomaly_score"] = anomaly_scores
        anomaly_dataframe["anomaly_rank"] = (
            anomaly_ranks.astype(int)
        )

        return anomaly_dataframe

    @classmethod
    def compare(
        cls,
        rule_batch_result: dict[str, Any],
        anomaly_batch_result: dict[str, Any],
        top_n: int = 20,
    ) -> dict[str, Any]:
        """
        Compare customer priorities from both evaluation methods.

        Returns:
            comparison: All customers with both method rankings.
            top_rule_based: Top-N customers by Rule-Based score.
            top_anomaly_based: Top-N customers by anomaly ranking.
            overlap: Customers appearing in both top-N lists.
            rule_only: Customers appearing only in Rule-Based top-N.
            anomaly_only: Customers appearing only in Isolation
                          Forest top-N.
            metadata: Comparison configuration and summary.
        """

        if not isinstance(rule_batch_result, dict):
            raise TypeError(
                "Rule-Based batch result must be a dictionary."
            )

        if not isinstance(anomaly_batch_result, dict):
            raise TypeError(
                "Anomaly-Based batch result must be a dictionary."
            )

        if (
            isinstance(top_n, bool)
            or not isinstance(top_n, int)
            or top_n < 1
        ):
            raise ValueError(
                "top_n must be a positive integer."
            )

        rule_metadata = rule_batch_result.get("metadata")
        anomaly_metadata = anomaly_batch_result.get("metadata")

        cls.validate_metadata(
            rule_metadata,
            anomaly_metadata,
        )

        rule_dataframe = cls.prepare_rule_results(
            rule_batch_result.get("results")
        )

        anomaly_dataframe = cls.prepare_anomaly_results(
            anomaly_batch_result.get("ranking")
        )

        # Both methods must evaluate exactly the same customer cohort.
        rule_customer_ids = set(rule_dataframe["customer_id"])
        anomaly_customer_ids = set(anomaly_dataframe["customer_id"])

        if rule_customer_ids != anomaly_customer_ids:
            rule_only_ids = sorted(
                rule_customer_ids - anomaly_customer_ids
            )

            anomaly_only_ids = sorted(
                anomaly_customer_ids - rule_customer_ids
            )

            raise ValueError(
                "Customer cohorts do not match. "
                f"Only in Rule-Based: {rule_only_ids[:10]}. "
                f"Only in Anomaly-Based: {anomaly_only_ids[:10]}."
            )

        comparison = rule_dataframe.merge(
            anomaly_dataframe,
            on="customer_id",
            how="inner",
            validate="one_to_one",
            suffixes=("_rule", "_anomaly"),
        )

        if len(comparison) != len(rule_dataframe):
            raise ValueError(
                "Comparison did not preserve all customer records."
            )

        comparison["rank_difference"] = (
            comparison["rule_rank"]
            - comparison["anomaly_rank"]
        )

        comparison = comparison.sort_values(
            by="rule_rank",
            ascending=True,
        ).reset_index(drop=True)

        effective_top_n = min(
            top_n,
            len(comparison),
        )

        top_rule_based = comparison.head(
            effective_top_n
        ).copy()

        top_anomaly_based = (
            comparison.sort_values(
                by="anomaly_rank",
                ascending=True,
            )
            .head(effective_top_n)
            .copy()
        )

        rule_top_ids = set(
            top_rule_based["customer_id"]
        )

        anomaly_top_ids = set(
            top_anomaly_based["customer_id"]
        )

        overlap_ids = rule_top_ids & anomaly_top_ids
        rule_only_ids = rule_top_ids - anomaly_top_ids
        anomaly_only_ids = anomaly_top_ids - rule_top_ids

        overlap = comparison[
            comparison["customer_id"].isin(overlap_ids)
        ].copy()

        rule_only = comparison[
            comparison["customer_id"].isin(rule_only_ids)
        ].copy()

        anomaly_only = comparison[
            comparison["customer_id"].isin(anomaly_only_ids)
        ].copy()

        union_count = len(
            rule_top_ids | anomaly_top_ids
        )

        jaccard_similarity = (
            len(overlap_ids) / union_count
            if union_count
            else 0.0
        )

        metadata = {
            "evaluation_as_of": rule_metadata["as_of"],
            "feature_pipeline_version": (
                rule_metadata["feature_pipeline_version"]
            ),
            "rule_method_version": (
                rule_metadata.get("method_version")
            ),
            "anomaly_model_version": (
                anomaly_metadata.get("model_version")
            ),
            "total_customers_compared": len(comparison),
            "top_n": top_n,
            "effective_top_n": effective_top_n,
            "rule_top_n_count": len(rule_top_ids),
            "anomaly_top_n_count": len(anomaly_top_ids),
            "overlap_count": len(overlap_ids),
            "rule_only_count": len(rule_only_ids),
            "anomaly_only_count": len(anomaly_only_ids),
            "jaccard_similarity": jaccard_similarity,
            "comparison_status": "completed",
        }

        return {
            "comparison": comparison,
            "top_rule_based": top_rule_based,
            "top_anomaly_based": top_anomaly_based,
            "overlap": overlap,
            "rule_only": rule_only,
            "anomaly_only": anomaly_only,
            "metadata": metadata,
        }

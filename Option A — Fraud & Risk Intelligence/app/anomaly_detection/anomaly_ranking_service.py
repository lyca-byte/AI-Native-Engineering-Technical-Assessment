
from typing import Any

import numpy as np
import pandas as pd


class AnomalyRankingService:
    """
    Rank customers by anomaly score.

    Ranking rules:
    1. Higher anomaly scores receive higher priority.
    2. Tied scores are ordered by customer_id ascending.
    3. Ranking starts from 1 and is sequential.
    """

    REQUIRED_COLUMNS = {
        "customer_id",
        "anomaly_score",
        "is_anomaly",
    }

    @classmethod
    def rank_customers(
        cls,
        scoring_result: dict[str, Any],
    ) -> dict[str, Any]:
        """Generate deterministic customer anomaly ranking."""

        if not isinstance(scoring_result, dict):
            raise TypeError(
                "scoring_result must be a dictionary."
            )

        scores = scoring_result.get("scores")
        scoring_metadata = scoring_result.get("metadata")

        if not isinstance(scores, pd.DataFrame):
            raise TypeError(
                "scoring_result['scores'] must be a pandas DataFrame."
            )

        if not isinstance(scoring_metadata, dict):
            raise ValueError(
                "Scoring result does not contain valid metadata."
            )

        missing_columns = (
            cls.REQUIRED_COLUMNS - set(scores.columns)
        )

        if missing_columns:
            raise ValueError(
                "Scoring results are missing required columns: "
                f"{sorted(missing_columns)}."
            )

        if scores.empty:
            raise ValueError(
                "Scoring results must not be empty."
            )

        if scores["customer_id"].isna().any():
            raise ValueError(
                "Customer IDs must not contain missing values."
            )

        if scores["customer_id"].duplicated().any():
            raise ValueError(
                "Customer IDs must be unique."
            )

        if scores["is_anomaly"].isna().any():
            raise ValueError(
                "Anomaly labels must not contain missing values."
            )

        if not scores["is_anomaly"].map(
            lambda value: isinstance(value, (bool, np.bool_))
        ).all():
            raise ValueError(
                "Anomaly labels must contain boolean values."
            )

        try:
            anomaly_scores = pd.to_numeric(
                scores["anomaly_score"],
                errors="raise",
            ).to_numpy(dtype=float)
        except (TypeError, ValueError):
            raise ValueError(
                "Anomaly scores must be numeric."
            ) from None

        if not np.isfinite(anomaly_scores).all():
            raise ValueError(
                "Anomaly scores must not contain NaN or infinity."
            )

        ranked_dataframe = scores.copy()

        ranked_dataframe["anomaly_score"] = anomaly_scores

        # Deterministic ordering:
        # 1. Anomaly score descending.
        # 2. Customer ID ascending when scores are tied.
        ranked_dataframe = ranked_dataframe.sort_values(
            by=["anomaly_score", "customer_id"],
            ascending=[False, True],
            kind="mergesort",
        ).reset_index(drop=True)

        ranked_dataframe.insert(
            0,
            "anomaly_rank",
            range(1, len(ranked_dataframe) + 1),
        )

        ranking_metadata = {
            **scoring_metadata,
            "ranked_records": len(ranked_dataframe),
            "ranking_method": (
                "anomaly_score descending, "
                "customer_id ascending for ties"
            ),
            "ranking_type": "sequential",
            "ranking_status": "completed",
        }

        return {
            "ranking": ranked_dataframe,
            "metadata": ranking_metadata,
            "dataset_summary": scoring_result.get(
                "dataset_summary"
            ),
        }

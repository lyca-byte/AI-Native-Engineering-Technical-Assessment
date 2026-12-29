
from typing import Any

import numpy as np
import pandas as pd


class FalsePositiveAnalysisService:
    """
    Analyze false positives from Rule-Based and Isolation Forest.

    False positives are identified exclusively from customers
    with confirmed_legitimate reviewed outcomes.

    This service does not modify risk scores, model predictions,
    thresholds, or training data.
    """

    RULE_BASED_THRESHOLD = 30

    REQUIRED_COLUMNS = {
        "customer_id",
        "outcome_group",
        "rule_rank",
        "anomaly_rank",
        "risk_score",
        "anomaly_score",
        "is_anomaly",
    }

    @classmethod
    def validate_evaluation_result(
        cls,
        evaluation_result: dict[str, Any],
    ) -> pd.DataFrame:
        """Validate reviewed outcome evaluation results."""

        if not isinstance(evaluation_result, dict):
            raise TypeError(
                "Evaluation result must be a dictionary."
            )

        metadata = evaluation_result.get("metadata")

        if not isinstance(metadata, dict):
            raise ValueError(
                "Evaluation metadata must be a dictionary."
            )

        if metadata.get("evaluation_status") != "completed":
            raise ValueError(
                "Reviewed outcome evaluation must be completed."
            )

        if metadata.get("labels_used_for_training") is not False:
            raise ValueError(
                "Reviewed outcomes must not be used for training."
            )

        legitimate = evaluation_result.get(
            "confirmed_legitimate"
        )

        if not isinstance(legitimate, pd.DataFrame):
            raise TypeError(
                "Confirmed legitimate results must be a DataFrame."
            )

        if legitimate.empty:
            raise ValueError(
                "Confirmed legitimate results must not be empty."
            )

        missing_columns = (
            cls.REQUIRED_COLUMNS - set(legitimate.columns)
        )

        if missing_columns:
            raise ValueError(
                "Confirmed legitimate results are missing columns: "
                f"{sorted(missing_columns)}."
            )

        legitimate = legitimate.copy()

        if legitimate["customer_id"].isna().any():
            raise ValueError(
                "Customer IDs must not contain missing values."
            )

        if legitimate["customer_id"].duplicated().any():
            raise ValueError(
                "Customer IDs must be unique."
            )

        if not (
            legitimate["outcome_group"] == "confirmed_legitimate"
        ).all():
            raise ValueError(
                "All records must have confirmed_legitimate outcomes."
            )

        expected_count = metadata.get(
            "confirmed_legitimate_count"
        )

        if (
            expected_count is not None
            and expected_count != len(legitimate)
        ):
            raise ValueError(
                "Confirmed legitimate customer count does not "
                "match evaluation metadata."
            )

        try:
            risk_scores = pd.to_numeric(
                legitimate["risk_score"],
                errors="raise",
            ).to_numpy(dtype=float)

            anomaly_scores = pd.to_numeric(
                legitimate["anomaly_score"],
                errors="raise",
            ).to_numpy(dtype=float)

            rule_ranks = pd.to_numeric(
                legitimate["rule_rank"],
                errors="raise",
            ).to_numpy(dtype=float)

            anomaly_ranks = pd.to_numeric(
                legitimate["anomaly_rank"],
                errors="raise",
            ).to_numpy(dtype=float)

        except (TypeError, ValueError):
            raise ValueError(
                "Scores and ranks must contain numeric values."
            ) from None

        if not np.isfinite(risk_scores).all():
            raise ValueError(
                "Risk scores must contain finite values."
            )

        if not np.isfinite(anomaly_scores).all():
            raise ValueError(
                "Anomaly scores must contain finite values."
            )

        if ((risk_scores < 0) | (risk_scores > 100)).any():
            raise ValueError(
                "Risk scores must be between 0 and 100."
            )

        for name, ranks in [
            ("Rule-Based", rule_ranks),
            ("Anomaly", anomaly_ranks),
        ]:
            if (
                not np.isfinite(ranks).all()
                or not np.equal(ranks, np.floor(ranks)).all()
                or (ranks < 1).any()
            ):
                raise ValueError(
                    f"{name} ranks must be positive finite integers."
                )

        if not legitimate["is_anomaly"].map(
            lambda value: isinstance(value, (bool, np.bool_))
        ).all():
            raise ValueError(
                "Anomaly labels must contain boolean values."
            )

        legitimate["risk_score"] = risk_scores
        legitimate["anomaly_score"] = anomaly_scores
        legitimate["rule_rank"] = rule_ranks.astype(int)
        legitimate["anomaly_rank"] = anomaly_ranks.astype(int)

        return legitimate

    @classmethod
    def analyze(
        cls,
        evaluation_result: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Identify and compare false positives from both methods.

        Only confirmed_legitimate customers are considered.

        Returns:
            rule_false_positives:
                Customers flagged by Rule-Based.
            anomaly_false_positives:
                Customers flagged by Isolation Forest.
            overlap:
                Customers flagged by both methods.
            rule_only:
                Customers flagged only by Rule-Based.
            anomaly_only:
                Customers flagged only by Isolation Forest.
            metadata:
                Counts, rates, thresholds, and analysis status.
        """

        legitimate = cls.validate_evaluation_result(
            evaluation_result
        )

        # Rule-Based false positives:
        # confirmed legitimate customers with risk_score >= 30.
        rule_false_positives = legitimate[
            legitimate["risk_score"]
            >= cls.RULE_BASED_THRESHOLD
        ].copy()

        rule_false_positives = rule_false_positives.sort_values(
            by=["risk_score", "customer_id"],
            ascending=[False, True],
            kind="mergesort",
        ).reset_index(drop=True)

        # Isolation Forest false positives:
        # confirmed legitimate customers classified as outliers.
        anomaly_false_positives = legitimate[
            legitimate["is_anomaly"]
        ].copy()

        anomaly_false_positives = (
            anomaly_false_positives.sort_values(
                by=["anomaly_score", "customer_id"],
                ascending=[False, True],
                kind="mergesort",
            ).reset_index(drop=True)
        )

        rule_ids = set(
            rule_false_positives["customer_id"]
        )

        anomaly_ids = set(
            anomaly_false_positives["customer_id"]
        )

        overlap_ids = rule_ids & anomaly_ids
        rule_only_ids = rule_ids - anomaly_ids
        anomaly_only_ids = anomaly_ids - rule_ids

        overlap = legitimate[
            legitimate["customer_id"].isin(overlap_ids)
        ].copy()

        rule_only = legitimate[
            legitimate["customer_id"].isin(rule_only_ids)
        ].copy()

        anomaly_only = legitimate[
            legitimate["customer_id"].isin(anomaly_only_ids)
        ].copy()

        overlap = overlap.sort_values(
            by="customer_id"
        ).reset_index(drop=True)

        rule_only = rule_only.sort_values(
            by="customer_id"
        ).reset_index(drop=True)

        anomaly_only = anomaly_only.sort_values(
            by="customer_id"
        ).reset_index(drop=True)

        legitimate_count = len(legitimate)

        rule_fp_count = len(rule_false_positives)
        anomaly_fp_count = len(anomaly_false_positives)

        metadata = {
            "total_confirmed_legitimate": legitimate_count,
            "rule_based": {
                "method_version": "rules_v1.0",
                "threshold": cls.RULE_BASED_THRESHOLD,
                "threshold_definition": "risk_score >= 30",
                "false_positive_count": rule_fp_count,
                "true_negative_count": (
                    legitimate_count - rule_fp_count
                ),
                "false_positive_rate": (
                    rule_fp_count / legitimate_count
                ),
            },
            "isolation_forest": {
                "classification_definition": (
                    "is_anomaly == True"
                ),
                "false_positive_count": anomaly_fp_count,
                "true_negative_count": (
                    legitimate_count - anomaly_fp_count
                ),
                "false_positive_rate": (
                    anomaly_fp_count / legitimate_count
                ),
            },
            "overlap_count": len(overlap_ids),
            "rule_only_count": len(rule_only_ids),
            "anomaly_only_count": len(anomaly_only_ids),
            "labels_used_for_training": False,
            "analysis_status": "completed",
        }

        return {
            "rule_false_positives": rule_false_positives,
            "anomaly_false_positives": anomaly_false_positives,
            "overlap": overlap,
            "rule_only": rule_only,
            "anomaly_only": anomaly_only,
            "metadata": metadata,
        }

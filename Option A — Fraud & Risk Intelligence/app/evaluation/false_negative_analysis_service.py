
from typing import Any

import numpy as np
import pandas as pd


class FalseNegativeAnalysisService:
    """
    Analyze false negatives from Rule-Based and Isolation Forest.

    False negatives are identified exclusively from customers
    with confirmed_fraud reviewed outcomes.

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

        fraud = evaluation_result.get("confirmed_fraud")

        if not isinstance(fraud, pd.DataFrame):
            raise TypeError(
                "Confirmed fraud results must be a DataFrame."
            )

        if fraud.empty:
            raise ValueError(
                "Confirmed fraud results must not be empty."
            )

        missing_columns = (
            cls.REQUIRED_COLUMNS - set(fraud.columns)
        )

        if missing_columns:
            raise ValueError(
                "Confirmed fraud results are missing columns: "
                f"{sorted(missing_columns)}."
            )

        fraud = fraud.copy()

        if fraud["customer_id"].isna().any():
            raise ValueError(
                "Customer IDs must not contain missing values."
            )

        if fraud["customer_id"].duplicated().any():
            raise ValueError(
                "Customer IDs must be unique."
            )

        if not (
            fraud["outcome_group"] == "confirmed_fraud"
        ).all():
            raise ValueError(
                "All records must have confirmed_fraud outcomes."
            )

        expected_count = metadata.get(
            "confirmed_fraud_count"
        )

        if (
            expected_count is not None
            and expected_count != len(fraud)
        ):
            raise ValueError(
                "Confirmed fraud customer count does not "
                "match evaluation metadata."
            )

        try:
            risk_scores = pd.to_numeric(
                fraud["risk_score"],
                errors="raise",
            ).to_numpy(dtype=float)

            anomaly_scores = pd.to_numeric(
                fraud["anomaly_score"],
                errors="raise",
            ).to_numpy(dtype=float)

            rule_ranks = pd.to_numeric(
                fraud["rule_rank"],
                errors="raise",
            ).to_numpy(dtype=float)

            anomaly_ranks = pd.to_numeric(
                fraud["anomaly_rank"],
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

        if not fraud["is_anomaly"].map(
            lambda value: isinstance(value, (bool, np.bool_))
        ).all():
            raise ValueError(
                "Anomaly labels must contain boolean values."
            )

        fraud["risk_score"] = risk_scores
        fraud["anomaly_score"] = anomaly_scores
        fraud["rule_rank"] = rule_ranks.astype(int)
        fraud["anomaly_rank"] = anomaly_ranks.astype(int)

        return fraud

    @classmethod
    def analyze(
        cls,
        evaluation_result: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Identify and compare false negatives from both methods.

        Only confirmed_fraud customers are considered.

        Returns:
            rule_false_negatives:
                Confirmed fraud customers not flagged by Rule-Based.
            anomaly_false_negatives:
                Confirmed fraud customers not flagged by Isolation Forest.
            overlap:
                Customers missed by both methods.
            rule_only:
                Customers missed only by Rule-Based.
            anomaly_only:
                Customers missed only by Isolation Forest.
            metadata:
                Counts, rates, thresholds, and analysis status.
        """

        fraud = cls.validate_evaluation_result(
            evaluation_result
        )

        # Rule-Based false negatives:
        # Confirmed fraud customers with risk_score < 30.
        rule_false_negatives = fraud[
            fraud["risk_score"] < cls.RULE_BASED_THRESHOLD
        ].copy()

        rule_false_negatives = (
            rule_false_negatives.sort_values(
                by=["risk_score", "customer_id"],
                ascending=[True, True],
                kind="mergesort",
            ).reset_index(drop=True)
        )

        # Isolation Forest false negatives:
        # Confirmed fraud customers classified as inliers.
        anomaly_false_negatives = fraud[
            ~fraud["is_anomaly"]
        ].copy()

        anomaly_false_negatives = (
            anomaly_false_negatives.sort_values(
                by=["anomaly_score", "customer_id"],
                ascending=[True, True],
                kind="mergesort",
            ).reset_index(drop=True)
        )

        rule_ids = set(
            rule_false_negatives["customer_id"]
        )

        anomaly_ids = set(
            anomaly_false_negatives["customer_id"]
        )

        overlap_ids = rule_ids & anomaly_ids
        rule_only_ids = rule_ids - anomaly_ids
        anomaly_only_ids = anomaly_ids - rule_ids

        overlap = fraud[
            fraud["customer_id"].isin(overlap_ids)
        ].copy()

        rule_only = fraud[
            fraud["customer_id"].isin(rule_only_ids)
        ].copy()

        anomaly_only = fraud[
            fraud["customer_id"].isin(anomaly_only_ids)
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

        fraud_count = len(fraud)

        rule_fn_count = len(rule_false_negatives)
        anomaly_fn_count = len(anomaly_false_negatives)

        metadata = {
            "total_confirmed_fraud": fraud_count,
            "rule_based": {
                "method_version": "rules_v1.0",
                "threshold": cls.RULE_BASED_THRESHOLD,
                "threshold_definition": "risk_score < 30",
                "false_negative_count": rule_fn_count,
                "true_positive_count": (
                    fraud_count - rule_fn_count
                ),
                "false_negative_rate": (
                    rule_fn_count / fraud_count
                ),
            },
            "isolation_forest": {
                "classification_definition": (
                    "is_anomaly == False"
                ),
                "false_negative_count": anomaly_fn_count,
                "true_positive_count": (
                    fraud_count - anomaly_fn_count
                ),
                "false_negative_rate": (
                    anomaly_fn_count / fraud_count
                ),
            },
            "overlap_count": len(overlap_ids),
            "rule_only_count": len(rule_only_ids),
            "anomaly_only_count": len(anomaly_only_ids),
            "labels_used_for_training": False,
            "analysis_status": "completed",
        }

        return {
            "rule_false_negatives": rule_false_negatives,
            "anomaly_false_negatives": anomaly_false_negatives,
            "overlap": overlap,
            "rule_only": rule_only,
            "anomaly_only": anomaly_only,
            "metadata": metadata,
        }

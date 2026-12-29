
from typing import Any

import numpy as np
import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


class ClassificationMetricsService:
    """
    Calculate classification metrics for Rule-Based and
    Isolation Forest methods using confirmed reviewed outcomes.

    Only confirmed_fraud and confirmed_legitimate labels are
    included. Inconclusive and unreviewed customers are excluded.

    This service does not train models or modify scoring results.
    """

    RULE_RISK_THRESHOLD = 30.0

    REQUIRED_COLUMNS = {
        "customer_id",
        "risk_score",
        "is_anomaly",
        "outcome_group",
    }

    VALID_BINARY_OUTCOMES = {
        "confirmed_fraud",
        "confirmed_legitimate",
    }

    @classmethod
    def prepare_evaluation_data(
        cls,
        reviewed_evaluation_result: dict[str, Any],
    ) -> pd.DataFrame:
        """Extract and validate confirmed binary-labeled customers."""

        if not isinstance(reviewed_evaluation_result, dict):
            raise TypeError(
                "Reviewed evaluation result must be a dictionary."
            )

        metadata = reviewed_evaluation_result.get("metadata")

        if not isinstance(metadata, dict):
            raise ValueError(
                "Reviewed evaluation metadata must be a dictionary."
            )

        if metadata.get("evaluation_status") != "completed":
            raise ValueError(
                "Reviewed outcome evaluation is not completed."
            )

        if metadata.get("labels_used_for_training") is not False:
            raise ValueError(
                "Reviewed outcomes must remain evaluation-only."
            )

        results = reviewed_evaluation_result.get("results")

        if not isinstance(results, pd.DataFrame):
            raise TypeError(
                "Reviewed evaluation results must be a DataFrame."
            )

        if results.empty:
            raise ValueError(
                "Reviewed evaluation results must not be empty."
            )

        missing_columns = (
            cls.REQUIRED_COLUMNS - set(results.columns)
        )

        if missing_columns:
            raise ValueError(
                "Reviewed evaluation results are missing columns: "
                f"{sorted(missing_columns)}."
            )

        if results["customer_id"].isna().any():
            raise ValueError(
                "Evaluation customer IDs must not be missing."
            )

        if results["customer_id"].duplicated().any():
            raise ValueError(
                "Evaluation customer IDs must be unique."
            )

        # Keep only confirmed binary labels.
        evaluation_data = results[
            results["outcome_group"].isin(
                cls.VALID_BINARY_OUTCOMES
            )
        ].copy()

        if evaluation_data.empty:
            raise ValueError(
                "No confirmed binary-labeled customers are available."
            )

        # Ensure the two confirmed classes are represented.
        available_outcomes = set(
            evaluation_data["outcome_group"]
        )

        if available_outcomes != cls.VALID_BINARY_OUTCOMES:
            raise ValueError(
                "Both confirmed fraud and confirmed legitimate "
                "labels are required for binary evaluation."
            )

        try:
            risk_scores = pd.to_numeric(
                evaluation_data["risk_score"],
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

        if evaluation_data["is_anomaly"].isna().any():
            raise ValueError(
                "Isolation Forest anomaly labels must not be missing."
            )

        if not evaluation_data["is_anomaly"].map(
            lambda value: isinstance(value, (bool, np.bool_))
        ).all():
            raise ValueError(
                "Isolation Forest anomaly labels must be boolean."
            )

        evaluation_data["risk_score"] = risk_scores

        # Confirmed fraud is the positive class (1).
        evaluation_data["actual_label"] = (
            evaluation_data["outcome_group"]
            .map(
                {
                    "confirmed_fraud": 1,
                    "confirmed_legitimate": 0,
                }
            )
            .astype(int)
        )

        # Rule-Based classification uses the existing Phase 6
        # Medium-risk category boundary.
        evaluation_data["rule_prediction"] = (
            evaluation_data["risk_score"]
            >= cls.RULE_RISK_THRESHOLD
        ).astype(int)

        # Isolation Forest classification uses its existing
        # statistical outlier prediction.
        evaluation_data["anomaly_prediction"] = (
            evaluation_data["is_anomaly"]
            .astype(int)
        )

        return evaluation_data.reset_index(drop=True)

    @staticmethod
    def calculate_method_metrics(
        actual_labels: np.ndarray,
        predicted_labels: np.ndarray,
    ) -> dict[str, Any]:
        """Calculate binary classification metrics and confusion matrix."""

        matrix = confusion_matrix(
            actual_labels,
            predicted_labels,
            labels=[0, 1],
        )

        true_negative, false_positive, false_negative, true_positive = (
            matrix.ravel()
        )

        return {
            "accuracy": float(
                accuracy_score(
                    actual_labels,
                    predicted_labels,
                )
            ),
            "precision": float(
                precision_score(
                    actual_labels,
                    predicted_labels,
                    zero_division=0,
                )
            ),
            "recall": float(
                recall_score(
                    actual_labels,
                    predicted_labels,
                    zero_division=0,
                )
            ),
            "f1_score": float(
                f1_score(
                    actual_labels,
                    predicted_labels,
                    zero_division=0,
                )
            ),
            "confusion_matrix": {
                "true_negative": int(true_negative),
                "false_positive": int(false_positive),
                "false_negative": int(false_negative),
                "true_positive": int(true_positive),
            },
            "predicted_fraud_count": int(
                np.sum(predicted_labels == 1)
            ),
            "predicted_legitimate_count": int(
                np.sum(predicted_labels == 0)
            ),
        }

    @classmethod
    def evaluate(
        cls,
        reviewed_evaluation_result: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Evaluate both methods using the same confirmed labels.

        Positive class: confirmed_fraud.
        Negative class: confirmed_legitimate.
        """

        evaluation_data = cls.prepare_evaluation_data(
            reviewed_evaluation_result
        )

        actual_labels = evaluation_data[
            "actual_label"
        ].to_numpy(dtype=int)

        rule_predictions = evaluation_data[
            "rule_prediction"
        ].to_numpy(dtype=int)

        anomaly_predictions = evaluation_data[
            "anomaly_prediction"
        ].to_numpy(dtype=int)

        rule_metrics = cls.calculate_method_metrics(
            actual_labels=actual_labels,
            predicted_labels=rule_predictions,
        )

        anomaly_metrics = cls.calculate_method_metrics(
            actual_labels=actual_labels,
            predicted_labels=anomaly_predictions,
        )

        fraud_count = int(
            np.sum(actual_labels == 1)
        )

        legitimate_count = int(
            np.sum(actual_labels == 0)
        )

        metadata = {
            "evaluation_status": "completed",
            "evaluation_records": len(evaluation_data),
            "confirmed_fraud_count": fraud_count,
            "confirmed_legitimate_count": legitimate_count,
            "positive_class": "confirmed_fraud",
            "negative_class": "confirmed_legitimate",
            "rule_risk_threshold": cls.RULE_RISK_THRESHOLD,
            "rule_threshold_interpretation": (
                "Risk score >= 30 is classified as positive, "
                "following the existing Medium risk category boundary."
            ),
            "anomaly_classification_interpretation": (
                "Isolation Forest is_anomaly=True is classified "
                "as positive. It represents a statistical outlier, "
                "not confirmed fraud."
            ),
            "inconclusive_excluded": True,
            "unreviewed_excluded": True,
            "labels_used_for_training": False,
            "is_probability": False,
        }

        return {
            "rule_based": rule_metrics,
            "isolation_forest": anomaly_metrics,
            "evaluation_data": evaluation_data,
            "metadata": metadata,
        }

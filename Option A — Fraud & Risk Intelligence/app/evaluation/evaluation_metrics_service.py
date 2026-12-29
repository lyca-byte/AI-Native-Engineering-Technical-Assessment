
import math
from numbers import Real
from typing import Any

import pandas as pd


class EvaluationMetricsService:
    """
    Calculate binary classification metrics for fraud detection methods.

    Positive class:
        confirmed_fraud

    Negative class:
        confirmed_legitimate

    Reviewed outcomes are used only for retrospective evaluation.
    """

    RULE_BASED_THRESHOLD = 30

    REQUIRED_COLUMNS = {
        "customer_id",
        "risk_score",
        "is_anomaly",
        "outcome_group",
    }

    @staticmethod
    def _validate_evaluation_result(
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
                "Reviewed outcomes must not be used for model training."
            )

        results = evaluation_result.get("results")

        if not isinstance(results, pd.DataFrame):
            raise TypeError(
                "Evaluation results must be a pandas DataFrame."
            )

        if results.empty:
            raise ValueError(
                "Evaluation results must not be empty."
            )

        missing_columns = (
            EvaluationMetricsService.REQUIRED_COLUMNS
            - set(results.columns)
        )

        if missing_columns:
            raise ValueError(
                "Evaluation results are missing columns: "
                f"{sorted(missing_columns)}."
            )

        results = results.copy()

        if results["customer_id"].isna().any():
            raise ValueError(
                "Customer IDs must not be missing."
            )

        if results["customer_id"].duplicated().any():
            raise ValueError(
                "Customer IDs must be unique."
            )

        valid_outcomes = {
            "confirmed_fraud",
            "confirmed_legitimate",
            "inconclusive",
            "unreviewed",
        }

        if not results["outcome_group"].isin(
            valid_outcomes
        ).all():
            raise ValueError(
                "Evaluation results contain unknown outcome groups."
            )

        if not results["is_anomaly"].map(
            lambda value: isinstance(value, bool)
            or type(value).__name__ == "bool_"
        ).all():
            raise ValueError(
                "Isolation Forest labels must be boolean."
            )

        return results

    @staticmethod
    def _calculate_binary_metrics(
        actual: pd.Series,
        predicted: pd.Series,
    ) -> dict[str, Any]:
        """
        Calculate metrics using fraud as the positive class.

        TP: Fraud correctly identified.
        TN: Legitimate correctly identified.
        FP: Legitimate incorrectly flagged as fraud.
        FN: Fraud incorrectly classified as legitimate.
        """

        actual_positive = actual.astype(bool)
        predicted_positive = predicted.astype(bool)

        true_positive = int(
            (actual_positive & predicted_positive).sum()
        )

        true_negative = int(
            (~actual_positive & ~predicted_positive).sum()
        )

        false_positive = int(
            (~actual_positive & predicted_positive).sum()
        )

        false_negative = int(
            (actual_positive & ~predicted_positive).sum()
        )

        total = (
            true_positive
            + true_negative
            + false_positive
            + false_negative
        )

        precision_denominator = (
            true_positive + false_positive
        )

        recall_denominator = (
            true_positive + false_negative
        )

        specificity_denominator = (
            true_negative + false_positive
        )

        precision = (
            true_positive / precision_denominator
            if precision_denominator
            else 0.0
        )

        recall = (
            true_positive / recall_denominator
            if recall_denominator
            else 0.0
        )

        specificity = (
            true_negative / specificity_denominator
            if specificity_denominator
            else 0.0
        )

        f1_score = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )

        accuracy = (
            (true_positive + true_negative) / total
            if total
            else 0.0
        )

        return {
            "sample_count": total,
            "confusion_matrix": {
                "true_positive": true_positive,
                "true_negative": true_negative,
                "false_positive": false_positive,
                "false_negative": false_negative,
            },
            "precision": precision,
            "recall": recall,
            "f1_score": f1_score,
            "accuracy": accuracy,
            "specificity": specificity,
        }

    @classmethod
    def evaluate(
        cls,
        evaluation_result: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Calculate Rule-Based and Isolation Forest metrics.

        Only confirmed_fraud and confirmed_legitimate records
        are included. Inconclusive and unreviewed records are excluded.
        """

        results = cls._validate_evaluation_result(
            evaluation_result
        )

        binary_results = results[
            results["outcome_group"].isin(
                {
                    "confirmed_fraud",
                    "confirmed_legitimate",
                }
            )
        ].copy()

        if binary_results.empty:
            raise ValueError(
                "No confirmed binary reviewed outcomes are available."
            )

        if binary_results["risk_score"].isna().any():
            raise ValueError(
                "Binary-labeled customers contain missing risk scores."
            )

        risk_scores = binary_results["risk_score"]

        if not pd.api.types.is_numeric_dtype(risk_scores):
            raise ValueError(
                "Risk scores must be numeric."
            )

        if not risk_scores.map(
            lambda value: (
                isinstance(value, Real)
                and not isinstance(value, bool)
                and math.isfinite(float(value))
            )
        ).all():
            raise ValueError(
                "Risk scores must contain finite numeric values."
            )

        actual = (
            binary_results["outcome_group"]
            == "confirmed_fraud"
        )

        rule_predictions = (
            risk_scores >= cls.RULE_BASED_THRESHOLD
        )

        anomaly_predictions = binary_results[
            "is_anomaly"
        ].astype(bool)

        rule_metrics = cls._calculate_binary_metrics(
            actual=actual,
            predicted=rule_predictions,
        )

        anomaly_metrics = cls._calculate_binary_metrics(
            actual=actual,
            predicted=anomaly_predictions,
        )

        metadata = evaluation_result["metadata"]

        return {
            "rule_based": {
                "method_version": "rules_v1.0",
                "classification_threshold": (
                    f"risk_score >= {cls.RULE_BASED_THRESHOLD}"
                ),
                "threshold_basis": (
                    "Existing Medium risk category boundary."
                ),
                "metrics": rule_metrics,
            },
            "isolation_forest": {
                "classification_threshold": (
                    "Isolation Forest predict() == -1"
                ),
                "threshold_basis": (
                    "Statistical outlier classification from "
                    "the trained Isolation Forest model."
                ),
                "metrics": anomaly_metrics,
            },
            "metadata": {
                "evaluation_as_of": metadata["evaluation_as_of"],
                "total_customers": len(results),
                "binary_labeled_count": len(binary_results),
                "confirmed_fraud_count": int(
                    (binary_results["outcome_group"]
                     == "confirmed_fraud").sum()
                ),
                "confirmed_legitimate_count": int(
                    (binary_results["outcome_group"]
                     == "confirmed_legitimate").sum()
                ),
                "excluded_inconclusive_count": int(
                    (results["outcome_group"]
                     == "inconclusive").sum()
                ),
                "excluded_unreviewed_count": int(
                    (results["outcome_group"]
                     == "unreviewed").sum()
                ),
                "positive_class": "confirmed_fraud",
                "negative_class": "confirmed_legitimate",
                "labels_used_for_training": False,
                "evaluation_status": "completed",
            },
        }

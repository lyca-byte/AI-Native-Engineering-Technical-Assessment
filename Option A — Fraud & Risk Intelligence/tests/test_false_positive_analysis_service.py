
import pandas as pd
import pytest

from app.evaluation.false_positive_analysis_service import (
    FalsePositiveAnalysisService,
)


def create_evaluation_result():
    """Create controlled reviewed outcome evaluation data."""

    legitimate = pd.DataFrame(
        [
            {
                "customer_id": "CUST001",
                "outcome_group": "confirmed_legitimate",
                "rule_rank": 1,
                "anomaly_rank": 3,
                "risk_score": 40,
                "anomaly_score": 0.20,
                "is_anomaly": True,
                "triggered_rules": ["TRANSACTION_SPIKE"],
                "reason_codes": ["HIGH_TRANSACTION_ACTIVITY"],
                "insufficient_evidence_rules": [],
                "evidence": {
                    "TRANSACTION_SPIKE": {
                        "actual": 8,
                        "threshold": 5,
                    }
                },
            },
            {
                "customer_id": "CUST002",
                "outcome_group": "confirmed_legitimate",
                "rule_rank": 2,
                "anomaly_rank": 1,
                "risk_score": 35,
                "anomaly_score": 0.25,
                "is_anomaly": True,
                "triggered_rules": ["REPEATED_FAILED_LOGINS"],
                "reason_codes": ["REPEATED_FAILED_LOGIN_ACTIVITY"],
                "insufficient_evidence_rules": [],
                "evidence": {},
            },
            {
                "customer_id": "CUST003",
                "outcome_group": "confirmed_legitimate",
                "rule_rank": 3,
                "anomaly_rank": 2,
                "risk_score": 20,
                "anomaly_score": 0.22,
                "is_anomaly": True,
                "triggered_rules": [],
                "reason_codes": [],
                "insufficient_evidence_rules": [],
                "evidence": {},
            },
            {
                "customer_id": "CUST004",
                "outcome_group": "confirmed_legitimate",
                "rule_rank": 4,
                "anomaly_rank": 4,
                "risk_score": 15,
                "anomaly_score": 0.10,
                "is_anomaly": False,
                "triggered_rules": [],
                "reason_codes": [],
                "insufficient_evidence_rules": [],
                "evidence": {},
            },
            {
                "customer_id": "CUST005",
                "outcome_group": "confirmed_legitimate",
                "rule_rank": 5,
                "anomaly_rank": 5,
                "risk_score": 0,
                "anomaly_score": 0.05,
                "is_anomaly": False,
                "triggered_rules": [],
                "reason_codes": [],
                "insufficient_evidence_rules": [],
                "evidence": {},
            },
            {
                "customer_id": "CUST006",
                "outcome_group": "confirmed_legitimate",
                "rule_rank": 6,
                "anomaly_rank": 6,
                "risk_score": 30,
                "anomaly_score": 0.08,
                "is_anomaly": False,
                "triggered_rules": ["NEW_DEVICE_ACTIVITY"],
                "reason_codes": ["NEW_DEVICE_DETECTED"],
                "insufficient_evidence_rules": [],
                "evidence": {},
            },
        ]
    )

    return {
        "confirmed_legitimate": legitimate,
        "metadata": {
            "evaluation_status": "completed",
            "labels_used_for_training": False,
            "confirmed_legitimate_count": len(legitimate),
        },
    }


def test_analyze_identifies_rule_based_false_positives():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    false_positives = result["rule_false_positives"]

    assert len(false_positives) == 3

    assert set(false_positives["customer_id"]) == {
        "CUST001",
        "CUST002",
        "CUST006",
    }

    assert (
        false_positives["risk_score"] >= 30
    ).all()


def test_analyze_identifies_isolation_forest_false_positives():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    false_positives = result["anomaly_false_positives"]

    assert len(false_positives) == 3

    assert set(false_positives["customer_id"]) == {
        "CUST001",
        "CUST002",
        "CUST003",
    }

    assert false_positives["is_anomaly"].all()


def test_analyze_identifies_overlap_between_methods():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    assert set(result["overlap"]["customer_id"]) == {
        "CUST001",
        "CUST002",
    }

    assert len(result["overlap"]) == 2


def test_analyze_identifies_method_only_false_positives():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    assert set(result["rule_only"]["customer_id"]) == {
        "CUST006",
    }

    assert set(result["anomaly_only"]["customer_id"]) == {
        "CUST003",
    }


def test_analyze_calculates_false_positive_rates():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    metadata = result["metadata"]

    assert metadata["total_confirmed_legitimate"] == 6

    assert (
        metadata["rule_based"]["false_positive_count"] == 3
    )

    assert (
        metadata["rule_based"]["true_negative_count"] == 3
    )

    assert (
        metadata["rule_based"]["false_positive_rate"] == 0.5
    )

    assert (
        metadata["isolation_forest"]["false_positive_count"] == 3
    )

    assert (
        metadata["isolation_forest"]["true_negative_count"] == 3
    )

    assert (
        metadata["isolation_forest"]["false_positive_rate"] == 0.5
    )


def test_analyze_preserves_rule_based_evidence():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    customer = result["rule_false_positives"].loc[
        lambda dataframe: (
            dataframe["customer_id"] == "CUST001"
        )
    ].iloc[0]

    assert customer["triggered_rules"] == [
        "TRANSACTION_SPIKE"
    ]

    assert customer["reason_codes"] == [
        "HIGH_TRANSACTION_ACTIVITY"
    ]

    assert customer["evidence"]["TRANSACTION_SPIKE"] == {
        "actual": 8,
        "threshold": 5,
    }


def test_analyze_sorts_rule_based_false_positives():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    scores = result["rule_false_positives"]["risk_score"].tolist()

    assert scores == sorted(scores, reverse=True)


def test_analyze_sorts_anomaly_false_positives():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    scores = (
        result["anomaly_false_positives"]["anomaly_score"].tolist()
    )

    assert scores == sorted(scores, reverse=True)


def test_analyze_does_not_modify_original_evaluation_result():
    evaluation_result = create_evaluation_result()

    original = evaluation_result[
        "confirmed_legitimate"
    ].copy(deep=True)

    FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    pd.testing.assert_frame_equal(
        evaluation_result["confirmed_legitimate"],
        original,
    )


def test_analyze_marks_reviewed_labels_as_evaluation_only():
    evaluation_result = create_evaluation_result()

    result = FalsePositiveAnalysisService.analyze(
        evaluation_result
    )

    assert (
        result["metadata"]["labels_used_for_training"]
        is False
    )

    assert (
        result["metadata"]["analysis_status"]
        == "completed"
    )


def test_analyze_rejects_non_dictionary_input():
    with pytest.raises(
        TypeError,
        match="Evaluation result must be a dictionary",
    ):
        FalsePositiveAnalysisService.analyze([])


def test_analyze_rejects_incomplete_metadata():
    evaluation_result = create_evaluation_result()
    evaluation_result["metadata"] = None

    with pytest.raises(
        ValueError,
        match="Evaluation metadata must be a dictionary",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_incomplete_evaluation():
    evaluation_result = create_evaluation_result()

    evaluation_result["metadata"]["evaluation_status"] = (
        "failed"
    )

    with pytest.raises(
        ValueError,
        match="must be completed",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_labels_used_for_training():
    evaluation_result = create_evaluation_result()

    evaluation_result["metadata"][
        "labels_used_for_training"
    ] = True

    with pytest.raises(
        ValueError,
        match="must not be used for training",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_missing_required_columns():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"] = (
        evaluation_result["confirmed_legitimate"].drop(
            columns=["anomaly_score"]
        )
    )

    with pytest.raises(
        ValueError,
        match="missing columns",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_non_legitimate_records():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "outcome_group",
    ] = "confirmed_fraud"

    with pytest.raises(
        ValueError,
        match="confirmed_legitimate outcomes",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_duplicate_customer_ids():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"].loc[
        1,
        "customer_id",
    ] = "CUST001"

    with pytest.raises(
        ValueError,
        match="must be unique",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_missing_customer_ids():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "customer_id",
    ] = None

    with pytest.raises(
        ValueError,
        match="must not contain missing values",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_non_finite_risk_scores():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"][
        "risk_score"
    ] = evaluation_result["confirmed_legitimate"][
        "risk_score"
    ].astype(float)

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "risk_score",
    ] = float("inf")

    with pytest.raises(
        ValueError,
        match="finite values",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_non_finite_anomaly_scores():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "anomaly_score",
    ] = float("nan")

    with pytest.raises(
        ValueError,
        match="finite values",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_invalid_risk_score_range():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "risk_score",
    ] = 101

    with pytest.raises(
        ValueError,
        match="between 0 and 100",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_non_boolean_anomaly_labels():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"][
        "is_anomaly"
    ] = evaluation_result["confirmed_legitimate"][
        "is_anomaly"
    ].astype(object)

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "is_anomaly",
    ] = "True"

    with pytest.raises(
        ValueError,
        match="must contain boolean values",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


def test_analyze_rejects_invalid_rule_ranks():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "rule_rank",
    ] = 0

    with pytest.raises(
        ValueError,
        match="Rule-Based ranks must be positive",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )



def test_analyze_rejects_invalid_anomaly_ranks():
    evaluation_result = create_evaluation_result()

    evaluation_result["confirmed_legitimate"][
        "anomaly_rank"
    ] = evaluation_result["confirmed_legitimate"][
        "anomaly_rank"
    ].astype(float)

    evaluation_result["confirmed_legitimate"].loc[
        0,
        "anomaly_rank",
    ] = 1.5

    with pytest.raises(
        ValueError,
        match="Anomaly ranks must be positive",
    ):
        FalsePositiveAnalysisService.analyze(
            evaluation_result
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
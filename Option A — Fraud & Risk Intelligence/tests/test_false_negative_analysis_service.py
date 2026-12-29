
import pytest
import pandas as pd

from app.evaluation.false_negative_analysis_service import (
    FalseNegativeAnalysisService,
)


def create_evaluation_result():
    confirmed_fraud = pd.DataFrame(
        [
            {
                "customer_id": "CUST001",
                "outcome_group": "confirmed_fraud",
                "rule_rank": 1,
                "anomaly_rank": 1,
                "risk_score": 20,
                "anomaly_score": 0.10,
                "is_anomaly": False,
                "evidence": {"triggered_rules": []},
            },
            {
                "customer_id": "CUST002",
                "outcome_group": "confirmed_fraud",
                "rule_rank": 2,
                "anomaly_rank": 2,
                "risk_score": 25,
                "anomaly_score": 0.09,
                "is_anomaly": True,
                "evidence": {"triggered_rules": []},
            },
            {
                "customer_id": "CUST003",
                "outcome_group": "confirmed_fraud",
                "rule_rank": 3,
                "anomaly_rank": 3,
                "risk_score": 40,
                "anomaly_score": 0.08,
                "is_anomaly": False,
                "evidence": {"triggered_rules": ["TRANSACTION_SPIKE"]},
            },
            {
                "customer_id": "CUST004",
                "outcome_group": "confirmed_fraud",
                "rule_rank": 4,
                "anomaly_rank": 4,
                "risk_score": 30,
                "anomaly_score": 0.07,
                "is_anomaly": True,
                "evidence": {"triggered_rules": ["NEW_DEVICE_ACTIVITY"]},
            },
            {
                "customer_id": "CUST005",
                "outcome_group": "confirmed_fraud",
                "rule_rank": 5,
                "anomaly_rank": 5,
                "risk_score": 60,
                "anomaly_score": 0.06,
                "is_anomaly": True,
                "evidence": {"triggered_rules": ["REPEATED_FAILED_LOGINS"]},
            },
            {
                "customer_id": "CUST006",
                "outcome_group": "confirmed_fraud",
                "rule_rank": 6,
                "anomaly_rank": 6,
                "risk_score": 80,
                "anomaly_score": 0.05,
                "is_anomaly": True,
                "evidence": {"triggered_rules": ["UNUSUAL_TRANSACTION_AMOUNT"]},
            },
        ]
    )

    return {
        "confirmed_fraud": confirmed_fraud,
        "metadata": {
            "evaluation_status": "completed",
            "confirmed_fraud_count": 6,
            "labels_used_for_training": False,
        },
    }


def test_analyze_false_negatives_successfully():
    result = create_evaluation_result()

    analysis = FalseNegativeAnalysisService.analyze(result)

    assert analysis["metadata"]["analysis_status"] == "completed"
    assert analysis["metadata"]["total_confirmed_fraud"] == 6

    assert len(analysis["rule_false_negatives"]) == 2
    assert len(analysis["anomaly_false_negatives"]) == 2

    assert len(analysis["overlap"]) == 1
    assert len(analysis["rule_only"]) == 1
    assert len(analysis["anomaly_only"]) == 1

    assert set(analysis["overlap"]["customer_id"]) == {"CUST001"}
    assert set(analysis["rule_only"]["customer_id"]) == {"CUST002"}
    assert set(analysis["anomaly_only"]["customer_id"]) == {"CUST003"}


def test_rule_based_false_negative_threshold():
    result = create_evaluation_result()

    analysis = FalseNegativeAnalysisService.analyze(result)

    false_negative_ids = set(
        analysis["rule_false_negatives"]["customer_id"]
    )

    assert false_negative_ids == {"CUST001", "CUST002"}

    # Score tepat 30 bukan false negative.
    assert "CUST004" not in false_negative_ids


def test_isolation_forest_false_negative_definition():
    result = create_evaluation_result()

    analysis = FalseNegativeAnalysisService.analyze(result)

    false_negative_ids = set(
        analysis["anomaly_false_negatives"]["customer_id"]
    )

    assert false_negative_ids == {"CUST001", "CUST003"}



def test_false_negative_rate_calculation():
    result = create_evaluation_result()

    analysis = FalseNegativeAnalysisService.analyze(result)
    metadata = analysis["metadata"]

    rule_metrics = metadata["rule_based"]
    anomaly_metrics = metadata["isolation_forest"]

    assert rule_metrics["false_negative_count"] == 2
    assert anomaly_metrics["false_negative_count"] == 2

    assert rule_metrics["true_positive_count"] == 4
    assert anomaly_metrics["true_positive_count"] == 4

    assert rule_metrics["false_negative_rate"] == pytest.approx(2 / 6)
    assert anomaly_metrics["false_negative_rate"] == pytest.approx(2 / 6)



def test_false_negative_results_are_sorted():
    result = create_evaluation_result()

    analysis = FalseNegativeAnalysisService.analyze(result)

    rule_scores = analysis["rule_false_negatives"]["risk_score"].tolist()
    anomaly_scores = analysis["anomaly_false_negatives"][
        "anomaly_score"
    ].tolist()

    assert rule_scores == sorted(rule_scores)
    assert anomaly_scores == sorted(anomaly_scores)


def test_evidence_columns_are_preserved():
    result = create_evaluation_result()

    analysis = FalseNegativeAnalysisService.analyze(result)

    assert "evidence" in analysis["rule_false_negatives"].columns
    assert "evidence" in analysis["anomaly_false_negatives"].columns

    customer = analysis["rule_false_negatives"].loc[
        analysis["rule_false_negatives"]["customer_id"] == "CUST001"
    ].iloc[0]

    assert customer["evidence"] == {"triggered_rules": []}


def test_analysis_does_not_modify_original_data():
    result = create_evaluation_result()
    original = result["confirmed_fraud"].copy(deep=True)

    FalseNegativeAnalysisService.analyze(result)

    pd.testing.assert_frame_equal(result["confirmed_fraud"], original)


def test_labels_are_not_used_for_training():
    result = create_evaluation_result()

    analysis = FalseNegativeAnalysisService.analyze(result)

    assert analysis["metadata"]["labels_used_for_training"] is False


def test_invalid_input_type_is_rejected():
    with pytest.raises((TypeError, ValueError)):
        FalseNegativeAnalysisService.analyze(None)


def test_missing_metadata_is_rejected():
    result = create_evaluation_result()
    result["metadata"] = {}

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_incomplete_evaluation_is_rejected():
    result = create_evaluation_result()
    result["metadata"]["evaluation_status"] = "failed"

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_labels_used_for_training_are_rejected():
    result = create_evaluation_result()
    result["metadata"]["labels_used_for_training"] = True

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_missing_required_column_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"] = result["confirmed_fraud"].drop(
        columns=["risk_score"]
    )

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_duplicate_customer_id_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"].loc[1, "customer_id"] = "CUST001"

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_missing_customer_id_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"].loc[0, "customer_id"] = None

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_non_fraud_outcome_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"].loc[0, "outcome_group"] = "confirmed_legitimate"

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_non_finite_risk_score_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"]["risk_score"] = (
        result["confirmed_fraud"]["risk_score"].astype(float)
    )
    result["confirmed_fraud"].loc[0, "risk_score"] = float("inf")

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_risk_score_outside_valid_range_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"].loc[0, "risk_score"] = 101

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_non_finite_anomaly_score_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"]["anomaly_score"] = (
        result["confirmed_fraud"]["anomaly_score"].astype(float)
    )
    result["confirmed_fraud"].loc[0, "anomaly_score"] = float("nan")

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_invalid_anomaly_label_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"]["is_anomaly"] = (
        result["confirmed_fraud"]["is_anomaly"].astype(object)
    )
    result["confirmed_fraud"].loc[0, "is_anomaly"] = "False"

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_invalid_rank_is_rejected():
    result = create_evaluation_result()
    result["confirmed_fraud"]["rule_rank"] = (
        result["confirmed_fraud"]["rule_rank"].astype(float)
    )
    result["confirmed_fraud"].loc[0, "rule_rank"] = 0

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


def test_confirmed_fraud_count_mismatch_is_rejected():
    result = create_evaluation_result()
    result["metadata"]["confirmed_fraud_count"] = 10

    with pytest.raises(ValueError):
        FalseNegativeAnalysisService.analyze(result)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

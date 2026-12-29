
import pandas as pd
import pytest

from app.evaluation.method_comparison_service import (
    MethodComparisonService,
)


AS_OF = "2026-10-31T17:00:00+00:00"
FEATURE_VERSION = "feature_pipeline_v1.0"


def create_rule_batch():
    """Create controlled Rule-Based batch results."""

    results = [
        {
            "customer_id": "CUST001",
            "risk_score": 90,
            "risk_category": "Critical",
            "triggered_rules": ["RULE_A"],
            "reason_codes": ["REASON_A"],
            "is_probability": False,
        },
        {
            "customer_id": "CUST002",
            "risk_score": 80,
            "risk_category": "Critical",
            "triggered_rules": ["RULE_B"],
            "reason_codes": ["REASON_B"],
            "is_probability": False,
        },
        {
            "customer_id": "CUST003",
            "risk_score": 80,
            "risk_category": "Critical",
            "triggered_rules": ["RULE_C"],
            "reason_codes": ["REASON_C"],
            "is_probability": False,
        },
        {
            "customer_id": "CUST004",
            "risk_score": 20,
            "risk_category": "Low",
            "triggered_rules": [],
            "reason_codes": [],
            "is_probability": False,
        },
    ]

    return {
        "results": results,
        "metadata": {
            "feature_pipeline_version": FEATURE_VERSION,
            "method_version": "rules_v1.0",
            "as_of": AS_OF,
            "processed_records": 4,
            "rules_per_customer": 5,
            "total_rule_evaluations": 20,
            "evaluation_status": "completed",
        },
    }


def create_anomaly_batch():
    """Create controlled Isolation Forest ranking results."""

    ranking = pd.DataFrame(
        [
            {
                "anomaly_rank": 1,
                "customer_id": "CUST003",
                "anomaly_score": 0.90,
                "is_anomaly": True,
            },
            {
                "anomaly_rank": 2,
                "customer_id": "CUST001",
                "anomaly_score": 0.80,
                "is_anomaly": True,
            },
            {
                "anomaly_rank": 3,
                "customer_id": "CUST004",
                "anomaly_score": 0.40,
                "is_anomaly": False,
            },
            {
                "anomaly_rank": 4,
                "customer_id": "CUST002",
                "anomaly_score": 0.30,
                "is_anomaly": False,
            },
        ]
    )

    return {
        "ranking": ranking,
        "metadata": {
            "feature_pipeline_version": FEATURE_VERSION,
            "model_version": "iforest_v1.0",
            "evaluation_as_of": AS_OF,
            "training_as_of": AS_OF,
            "same_training_and_evaluation_cohort": True,
            "batch_status": "completed",
        },
    }


def run_comparison(
    rule_batch=None,
    anomaly_batch=None,
    top_n=2,
):
    """Run comparison using default or supplied test data."""

    return MethodComparisonService.compare(
        rule_batch_result=(
            rule_batch if rule_batch is not None
            else create_rule_batch()
        ),
        anomaly_batch_result=(
            anomaly_batch if anomaly_batch is not None
            else create_anomaly_batch()
        ),
        top_n=top_n,
    )


def test_comparison_processes_all_customers():
    result = run_comparison()

    comparison = result["comparison"]

    assert len(comparison) == 4
    assert comparison["customer_id"].is_unique

    assert set(comparison["customer_id"]) == {
        "CUST001",
        "CUST002",
        "CUST003",
        "CUST004",
    }


def test_rule_based_ranking_and_tie_breaking():
    result = run_comparison()

    comparison = result["comparison"]

    assert comparison["customer_id"].tolist() == [
        "CUST001",
        "CUST002",
        "CUST003",
        "CUST004",
    ]

    assert comparison["rule_rank"].tolist() == [
        1, 2, 3, 4
    ]

    # CUST002 and CUST003 have the same risk score.
    # Customer ID ascending determines their order.
    assert (
        comparison.loc[
            comparison["customer_id"] == "CUST002",
            "rule_rank",
        ].iloc[0]
        <
        comparison.loc[
            comparison["customer_id"] == "CUST003",
            "rule_rank",
        ].iloc[0]
    )


def test_anomaly_ranking_is_preserved():
    result = run_comparison()

    comparison = result["comparison"]

    actual_ranks = dict(
        zip(
            comparison["customer_id"],
            comparison["anomaly_rank"],
        )
    )

    assert actual_ranks == {
        "CUST001": 2,
        "CUST002": 4,
        "CUST003": 1,
        "CUST004": 3,
    }


def test_top_n_overlap_and_method_specific_customers():
    result = run_comparison()

    assert set(
        result["top_rule_based"]["customer_id"]
    ) == {
        "CUST001",
        "CUST002",
    }

    assert set(
        result["top_anomaly_based"]["customer_id"]
    ) == {
        "CUST001",
        "CUST003",
    }

    assert result["overlap"]["customer_id"].tolist() == [
        "CUST001"
    ]

    assert result["rule_only"]["customer_id"].tolist() == [
        "CUST002"
    ]

    assert result["anomaly_only"]["customer_id"].tolist() == [
        "CUST003"
    ]


def test_rank_difference_is_calculated_correctly():
    result = run_comparison()

    comparison = result["comparison"].set_index(
        "customer_id"
    )

    assert comparison.loc[
        "CUST001", "rank_difference"
    ] == -1

    assert comparison.loc[
        "CUST002", "rank_difference"
    ] == -2

    assert comparison.loc[
        "CUST003", "rank_difference"
    ] == 2


def test_jaccard_similarity_and_metadata():
    result = run_comparison()

    metadata = result["metadata"]

    assert metadata["total_customers_compared"] == 4
    assert metadata["top_n"] == 2
    assert metadata["effective_top_n"] == 2
    assert metadata["overlap_count"] == 1
    assert metadata["rule_only_count"] == 1
    assert metadata["anomaly_only_count"] == 1

    # Intersection = 1, union = 3.
    assert metadata["jaccard_similarity"] == pytest.approx(
        1 / 3
    )

    assert metadata["comparison_status"] == "completed"
    assert metadata["rule_method_version"] == "rules_v1.0"
    assert metadata["anomaly_model_version"] == "iforest_v1.0"


def test_top_n_larger_than_cohort_is_supported():
    result = run_comparison(top_n=10)

    metadata = result["metadata"]

    assert metadata["top_n"] == 10
    assert metadata["effective_top_n"] == 4
    assert metadata["overlap_count"] == 4


@pytest.mark.parametrize(
    "invalid_top_n",
    [0, -1, 1.5, True, "2", None],
)
def test_invalid_top_n_is_rejected(invalid_top_n):
    with pytest.raises(
        ValueError,
        match="top_n must be a positive integer",
    ):
        run_comparison(top_n=invalid_top_n)


def test_different_as_of_is_rejected():
    anomaly_batch = create_anomaly_batch()

    anomaly_batch["metadata"]["evaluation_as_of"] = (
        "2026-10-30T17:00:00+00:00"
    )

    with pytest.raises(
        ValueError,
        match="as_of timestamps do not match",
    ):
        run_comparison(anomaly_batch=anomaly_batch)


def test_different_feature_pipeline_version_is_rejected():
    anomaly_batch = create_anomaly_batch()

    anomaly_batch["metadata"]["feature_pipeline_version"] = (
        "feature_pipeline_v0.9"
    )

    with pytest.raises(
        ValueError,
        match="feature pipeline versions do not match",
    ):
        run_comparison(anomaly_batch=anomaly_batch)


def test_different_customer_cohort_is_rejected():
    anomaly_batch = create_anomaly_batch()

    anomaly_batch["ranking"] = (
        anomaly_batch["ranking"].copy()
    )

    anomaly_batch["ranking"].loc[
        anomaly_batch["ranking"]["customer_id"] == "CUST004",
        "customer_id",
    ] = "CUST005"

    with pytest.raises(
        ValueError,
        match="Customer cohorts do not match",
    ):
        run_comparison(anomaly_batch=anomaly_batch)


def test_non_sequential_anomaly_ranking_is_rejected():
    anomaly_batch = create_anomaly_batch()

    anomaly_batch["ranking"] = (
        anomaly_batch["ranking"].copy()
    )

    anomaly_batch["ranking"].loc[
        anomaly_batch["ranking"]["customer_id"] == "CUST002",
        "anomaly_rank",
    ] = 3

    with pytest.raises(
        ValueError,
        match="Anomaly ranks must be sequential and unique",
    ):
        run_comparison(anomaly_batch=anomaly_batch)


def test_non_finite_rule_score_is_rejected():
    rule_batch = create_rule_batch()

    rule_batch["results"][0]["risk_score"] = float("nan")

    with pytest.raises(
        ValueError,
        match="risk scores must be finite",
    ):
        run_comparison(rule_batch=rule_batch)


def test_anomaly_training_cohort_mismatch_is_rejected():
    anomaly_batch = create_anomaly_batch()

    anomaly_batch["metadata"][
        "same_training_and_evaluation_cohort"
    ] = False

    with pytest.raises(
        ValueError,
        match="training and evaluation cohort must match",
    ):
        run_comparison(anomaly_batch=anomaly_batch)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

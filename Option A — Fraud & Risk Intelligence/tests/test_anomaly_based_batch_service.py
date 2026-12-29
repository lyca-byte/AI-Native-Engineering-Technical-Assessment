
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from app.database.connection import SessionLocal
from app.evaluation.anomaly_based_batch_service import (
    AnomalyBasedBatchService,
)
from app.anomaly_detection.model_persistence_service import (
    ModelPersistenceService,
)
from app.anomaly_detection.model_training_service import (
    ModelTrainingService,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)

FEATURE_PIPELINE_VERSION = "feature_pipeline_v1.0"


def test_anomaly_based_batch_evaluation_with_saved_model(
    monkeypatch,
):
    """Test batch evaluation using the existing persisted model."""

    db = SessionLocal()

    try:
        # Step 1: Load the persisted model for inspection.
        loaded_model = ModelPersistenceService.load()

        pipeline = loaded_model["pipeline"]
        training_metadata = loaded_model["training_metadata"]

        assert loaded_model["status"] == "loaded"

        # Verify the model was trained on the expected cohort.
        assert training_metadata["training_as_of"] == AS_OF.isoformat()

        # Capture fitted model state before batch evaluation.
        imputer_statistics_before = (
            pipeline.named_steps["imputer"].statistics_.copy()
        )

        estimator_count_before = len(
            pipeline.named_steps["model"].estimators_
        )

        # Batch evaluation must not invoke model training.
        def unexpected_training(*args, **kwargs):
            raise AssertionError(
                "Batch evaluation must not retrain the model."
            )

        monkeypatch.setattr(
            ModelTrainingService,
            "train",
            unexpected_training,
        )

        # Step 2: Run batch evaluation.
        batch_result = AnomalyBasedBatchService.evaluate_batch(
            db=db,
            as_of=AS_OF,
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        )

        ranking = batch_result["ranking"]
        scores = batch_result["scores"]
        excluded = batch_result["excluded"]
        metadata = batch_result["metadata"]

        # Step 3: Validate processed records.
        assert len(scores) == 300
        assert len(ranking) == 300
        assert ranking["customer_id"].nunique() == 300
        assert scores["customer_id"].nunique() == 300

        assert metadata["records_read"] == 300
        assert metadata["scored_records"] == 300
        assert metadata["excluded_records"] == 0
        assert len(excluded) == 0

        assert (
            metadata["records_read"]
            == metadata["scored_records"]
            + metadata["excluded_records"]
        )

        # Step 4: Validate score values.
        assert scores["customer_id"].notna().all()
        assert scores["anomaly_score"].notna().all()
        assert scores["decision_function_score"].notna().all()

        assert np.isfinite(
            scores["anomaly_score"].to_numpy()
        ).all()

        assert np.isfinite(
            scores["decision_function_score"].to_numpy()
        ).all()

        assert scores["is_anomaly"].notna().all()

        # Anomaly score is not a fraud probability.
        assert metadata["is_probability"] is False

        # Step 5: Validate ranking.
        assert ranking["anomaly_rank"].tolist() == list(
            range(1, 301)
        )

        assert ranking["anomaly_score"].is_monotonic_decreasing

        # Validate deterministic tie-breaking.
        for score, group in ranking.groupby("anomaly_score"):
            if len(group) > 1:
                assert group["customer_id"].tolist() == sorted(
                    group["customer_id"].tolist()
                )

        # Step 6: Validate metadata.
        assert metadata["evaluation_method"] == "isolation_forest"
        assert metadata["model_version"] == "iforest_v1.0"

        assert (
            metadata["feature_pipeline_version"]
            == FEATURE_PIPELINE_VERSION
        )

        assert metadata["training_as_of"] == AS_OF.isoformat()
        assert metadata["evaluation_as_of"] == AS_OF.isoformat()

        assert metadata["same_training_and_evaluation_cohort"] is True
        assert metadata["training_records"] == 300
        assert metadata["model_training_status"] == "completed"
        assert metadata["batch_status"] == "completed"
        assert metadata["scoring_status"] == "completed"
        assert metadata["ranking_status"] == "completed"

        # Step 7: Verify that the model was not refitted.
        np.testing.assert_array_equal(
            pipeline.named_steps["imputer"].statistics_,
            imputer_statistics_before,
        )

        assert len(
            pipeline.named_steps["model"].estimators_
        ) == estimator_count_before

        print("\nANOMALY-BASED BATCH EVALUATION")
        print("Training records:", metadata["training_records"])
        print("Records read:", metadata["records_read"])
        print("Scored records:", metadata["scored_records"])
        print("Excluded records:", metadata["excluded_records"])
        print("Ranked records:", metadata["ranked_records"])
        print("Model version:", metadata["model_version"])
        print("Feature count:", metadata["model_feature_count"])
        print("Batch status:", metadata["batch_status"])

        print("\nTOP 10 ANOMALY RANKING")
        print(ranking.head(10).to_string(index=False))

    finally:
        db.close()


def test_batch_rejects_different_training_as_of(monkeypatch):
    """Reject a model trained on a different point-in-time cohort."""

    different_metadata = {
        "model_version": "iforest_v1.0",
        "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
        "training_as_of": "2026-10-30T17:00:00+00:00",
        "training_records": 300,
        "training_status": "completed",
    }

    monkeypatch.setattr(
        ModelPersistenceService,
        "load",
        lambda: {
            "pipeline": None,
            "training_metadata": different_metadata,
            "status": "loaded",
        },
    )

    with pytest.raises(
        ValueError,
        match="training_as_of does not match",
    ):
        AnomalyBasedBatchService.evaluate_batch(
            db=None,
            as_of=AS_OF,
        )


def test_batch_rejects_different_feature_pipeline_version(
    monkeypatch,
):
    """Reject a model with an incompatible feature pipeline."""

    different_metadata = {
        "model_version": "iforest_v1.0",
        "feature_pipeline_version": "feature_pipeline_v0.9",
        "training_as_of": AS_OF.isoformat(),
        "training_records": 300,
        "training_status": "completed",
    }

    monkeypatch.setattr(
        ModelPersistenceService,
        "load",
        lambda: {
            "pipeline": None,
            "training_metadata": different_metadata,
            "status": "loaded",
        },
    )

    with pytest.raises(
        ValueError,
        match="feature pipeline version does not match",
    ):
        AnomalyBasedBatchService.evaluate_batch(
            db=None,
            as_of=AS_OF,
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        )


def test_batch_preserves_excluded_customer_details(monkeypatch):
    """Verify excluded customer IDs and reasons remain available."""

    excluded_records = [
        {
            "customer_id": "CUST-EXCLUDED-001",
            "exclusion_reason": "insufficient_history",
            "insufficient_features": [
                "transaction_count_7d",
            ],
        }
    ]

    dataset_summary = {
        "records_read": 2,
        "records_eligible": 1,
        "records_excluded": 1,
        "source_feature_count": 8,
        "feature_count": 7,
        "feature_columns": [
            "transaction_count_7d",
            "transaction_count_30d",
            "average_transaction_amount_30d",
            "max_transaction_amount_30d",
            "failed_login_count_7d",
            "distinct_devices_30d",
            "distinct_ip_count_30d",
        ],
        "excluded_features": ["new_device_count_7d"],
    }

    training_metadata = {
        "model_version": "iforest_v1.0",
        "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
        "training_as_of": AS_OF.isoformat(),
        "training_records": 300,
        "training_status": "completed",
    }

    monkeypatch.setattr(
        ModelPersistenceService,
        "load",
        lambda: {
            "pipeline": object(),
            "training_metadata": training_metadata,
            "status": "loaded",
        },
    )

    monkeypatch.setattr(
        "app.evaluation.anomaly_based_batch_service."
        "AnomalyDatasetService.build_dataset",
        lambda **kwargs: {
            "records_read": 2,
            "excluded": excluded_records,
            "summary": dataset_summary,
        },
    )

    scoring_result = {
        "scores": pd.DataFrame(
            [
                {
                    "customer_id": "CUST-ELIGIBLE-001",
                    "as_of": AS_OF,
                    "decision_function_score": 0.1,
                    "anomaly_score": -0.1,
                    "is_anomaly": False,
                    "model_version": "iforest_v1.0",
                    "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
                }
            ]
        ),
        "metadata": {
            "model_version": "iforest_v1.0",
            "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
            "scoring_as_of": AS_OF.isoformat(),
            "scored_records": 1,
            "excluded_records": 1,
            "model_feature_count": 7,
            "feature_columns": dataset_summary["feature_columns"],
            "score_definition": "-decision_function",
            "score_interpretation": (
                "Higher values indicate more anomalous behavior."
            ),
            "classification_definition": (
                "Isolation Forest predict(): -1 = statistical outlier, "
                "1 = inlier."
            ),
            "is_probability": False,
            "scoring_status": "completed",
        },
        "dataset_summary": dataset_summary,
    }

    monkeypatch.setattr(
        "app.evaluation.anomaly_based_batch_service."
        "AnomalyScoringService.generate_scores",
        lambda **kwargs: scoring_result,
    )

    result = AnomalyBasedBatchService.evaluate_batch(
        db=None,
        as_of=AS_OF,
    )

    assert len(result["ranking"]) == 1
    assert result["metadata"]["records_read"] == 2
    assert result["metadata"]["scored_records"] == 1
    assert result["metadata"]["excluded_records"] == 1

    assert result["excluded"] == excluded_records

    assert (
        result["excluded"][0]["customer_id"]
        == "CUST-EXCLUDED-001"
    )

    assert (
        result["excluded"][0]["exclusion_reason"]
        == "insufficient_history"
    )

    assert (
        result["excluded"][0]["insufficient_features"]
        == ["transaction_count_7d"]
    )


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))

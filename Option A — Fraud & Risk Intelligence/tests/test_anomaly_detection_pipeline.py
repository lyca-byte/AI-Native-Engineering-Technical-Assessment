
from datetime import datetime, timezone

import numpy as np
import pytest

from app.database.connection import SessionLocal
from app.anomaly_detection.model_training_service import (
    ModelTrainingService,
)
from app.anomaly_detection.model_persistence_service import (
    ModelPersistenceService,
)
from app.anomaly_detection.anomaly_scoring_service import (
    AnomalyScoringService,
)
from app.anomaly_detection.anomaly_ranking_service import (
    AnomalyRankingService,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)


def test_full_anomaly_detection_pipeline_with_saved_model(
    tmp_path,
):
    db = SessionLocal()

    model_path = tmp_path / "isolation_forest.joblib"
    config_path = tmp_path / "model_config.json"

    try:
        # Step 1: Train Isolation Forest.
        training_result = ModelTrainingService.train(
            db=db,
            as_of=AS_OF,
        )

        assert training_result["metadata"]["training_status"] == (
            "completed"
        )

        assert training_result["metadata"]["training_records"] == 300

        # Step 2: Save the trained model and configuration.
        save_result = ModelPersistenceService.save(
            training_result=training_result,
            model_path=model_path,
            config_path=config_path,
        )

        assert save_result["status"] == "saved"
        assert model_path.is_file()
        assert config_path.is_file()

        # Step 3: Load the saved model.
        loaded_result = ModelPersistenceService.load(
            model_path=model_path,
            config_path=config_path,
        )

        assert loaded_result["status"] == "loaded"

        loaded_pipeline = loaded_result["pipeline"]
        loaded_metadata = loaded_result["training_metadata"]

        assert loaded_metadata["model_version"] == "iforest_v1.0"
        assert (
            loaded_metadata["feature_pipeline_version"]
            == "feature_pipeline_v1.0"
        )

        # Adapt persistence output to the scoring service contract.
        scoring_training_result = {
            "pipeline": loaded_pipeline,
            "metadata": loaded_metadata,
        }

        # Capture fitted imputer statistics before scoring.
        imputer_statistics_before = (
            loaded_pipeline.named_steps["imputer"].statistics_.copy()
        )

        # Capture the number of fitted Isolation Forest estimators.
        estimator_count_before = len(
            loaded_pipeline.named_steps["model"].estimators_
        )

        # Step 4: Generate anomaly scores using the loaded model.
        scoring_result = AnomalyScoringService.generate_scores(
            db=db,
            training_result=scoring_training_result,
            as_of=AS_OF,
        )

        scores = scoring_result["scores"]
        scoring_metadata = scoring_result["metadata"]

        assert len(scores) == 300
        assert scores["customer_id"].nunique() == 300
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

        assert scores["is_anomaly"].map(
            lambda value: isinstance(value, (bool, np.bool_))
        ).all()

        assert scoring_metadata["scored_records"] == 300
        assert scoring_metadata["model_feature_count"] == 7
        assert scoring_metadata["is_probability"] is False
        assert scoring_metadata["scoring_status"] == "completed"

        # Verify scoring did not refit the loaded pipeline.
        np.testing.assert_array_equal(
            loaded_pipeline.named_steps["imputer"].statistics_,
            imputer_statistics_before,
        )

        assert len(
            loaded_pipeline.named_steps["model"].estimators_
        ) == estimator_count_before

        # Step 5: Rank customers using generated anomaly scores.
        ranking_result = AnomalyRankingService.rank_customers(
            scoring_result=scoring_result,
        )

        ranking = ranking_result["ranking"]
        ranking_metadata = ranking_result["metadata"]

        assert len(ranking) == 300
        assert ranking["customer_id"].nunique() == 300

        assert ranking["anomaly_rank"].tolist() == list(
            range(1, 301)
        )

        assert ranking["anomaly_score"].is_monotonic_decreasing

        assert ranking_metadata["ranked_records"] == 300
        assert ranking_metadata["ranking_type"] == "sequential"
        assert ranking_metadata["ranking_status"] == "completed"

        assert ranking_metadata["model_version"] == "iforest_v1.0"
        assert (
            ranking_metadata["feature_pipeline_version"]
            == "feature_pipeline_v1.0"
        )

        print("\nFULL ANOMALY DETECTION PIPELINE")
        print("Training records:", loaded_metadata["training_records"])
        print("Scored records:", scoring_metadata["scored_records"])
        print("Ranked records:", ranking_metadata["ranked_records"])
        print("Model version:", loaded_metadata["model_version"])
        print("Model features:", scoring_metadata["model_feature_count"])
        print("Scoring status:", scoring_metadata["scoring_status"])
        print("Ranking status:", ranking_metadata["ranking_status"])

        print("\nTOP 10 ANOMALY RANKING")
        print(ranking.head(10).to_string(index=False))

    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))

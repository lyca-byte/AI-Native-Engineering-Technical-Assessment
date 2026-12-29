
from datetime import datetime, timezone

import numpy as np
import pytest

from app.database.connection import SessionLocal
from app.anomaly_detection.model_training_service import (
    ModelTrainingService,
)
from app.anomaly_detection.anomaly_scoring_service import (
    AnomalyScoringService,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)


def test_generate_anomaly_scores_with_real_dataset():
    db = SessionLocal()

    try:
        training_result = ModelTrainingService.train(
            db=db,
            as_of=AS_OF,
        )

        pipeline = training_result["pipeline"]

        # Capture fitted preprocessing values before scoring.
        imputer_statistics_before = (
            pipeline.named_steps["imputer"].statistics_.copy()
        )

        result = AnomalyScoringService.generate_scores(
            db=db,
            training_result=training_result,
            as_of=AS_OF,
        )

        scores = result["scores"]
        metadata = result["metadata"]

        # Verify scoring output.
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

        # Verify score direction.
        np.testing.assert_allclose(
            scores["anomaly_score"].to_numpy(),
            -scores["decision_function_score"].to_numpy(),
        )

        # Verify metadata.
        assert metadata["model_version"] == "iforest_v1.0"
        assert (
            metadata["feature_pipeline_version"]
            == "feature_pipeline_v1.0"
        )

        assert metadata["scored_records"] == 300
        assert metadata["excluded_records"] == 0
        assert metadata["model_feature_count"] == 7
        assert metadata["score_definition"] == "-decision_function"
        assert metadata["is_probability"] is False
        assert metadata["scoring_status"] == "completed"

        # Verify scoring did not refit the imputer.
        np.testing.assert_array_equal(
            pipeline.named_steps["imputer"].statistics_,
            imputer_statistics_before,
        )

        print("\nANOMALY SCORING RESULT")
        for key, value in metadata.items():
            print(f"{key}: {value}")

        print("\nSCORE STATISTICS")
        print(scores["anomaly_score"].describe())

        print("\nSAMPLE SCORES")
        print(scores.head(10).to_string(index=False))

    finally:
        db.close()


def test_generate_scores_rejects_incompatible_pipeline_version():
    db = SessionLocal()

    try:
        training_result = ModelTrainingService.train(
            db=db,
            as_of=AS_OF,
        )

        with pytest.raises(
            ValueError,
            match="does not match",
        ):
            AnomalyScoringService.generate_scores(
                db=db,
                training_result=training_result,
                as_of=AS_OF,
                feature_pipeline_version="unknown_version",
            )

    finally:
        db.close()


def test_generate_scores_rejects_invalid_training_result():
    db = SessionLocal()

    try:
        with pytest.raises(
            ValueError,
            match="does not contain a model pipeline",
        ):
            AnomalyScoringService.generate_scores(
                db=db,
                training_result={},
                as_of=AS_OF,
            )

    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))

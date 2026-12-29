
from datetime import datetime, timezone

import pytest
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from app.database.connection import SessionLocal
from app.anomaly_detection.model_training_service import (
    ModelTrainingService,
)
from app.anomaly_detection.isolation_forest_service import (
    IsolationForestService,
)
from app.anomaly_detection.feature_preparation_service import (
    MODEL_FEATURE_COLUMNS,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)


def test_train_isolation_forest_with_real_dataset():
    db = SessionLocal()

    try:
        result = ModelTrainingService.train(
            db=db,
            as_of=AS_OF,
        )

        pipeline = result["pipeline"]
        metadata = result["metadata"]

        assert isinstance(pipeline, Pipeline)

        assert isinstance(
            pipeline.named_steps["imputer"],
            SimpleImputer,
        )

        assert isinstance(
            pipeline.named_steps["model"],
            IsolationForest,
        )

        # Verify that both preprocessing and model are fitted.
        assert hasattr(
            pipeline.named_steps["imputer"],
            "statistics_",
        )

        assert hasattr(
            pipeline.named_steps["model"],
            "estimators_",
        )

        # Verify training metadata.
        assert metadata["model_version"] == "iforest_v1.0"

        assert (
            metadata["feature_pipeline_version"]
            == "feature_pipeline_v1.0"
        )

        assert metadata["training_records"] == 300
        assert metadata["excluded_records"] == 0
        assert metadata["model_feature_count"] == 7

        assert metadata["feature_columns"] == list(
            MODEL_FEATURE_COLUMNS
        )

        assert metadata["excluded_features"] == [
            "new_device_count_7d"
        ]

        assert metadata["training_status"] == "completed"

        assert metadata["training_as_of"] == AS_OF.isoformat()

        # Verify Isolation Forest configuration.
        model = pipeline.named_steps["model"]

        assert model.n_estimators == 200
        assert model.random_state == 42
        assert model.contamination == "auto"

        print("\nISOLATION FOREST TRAINING RESULT")
        for key, value in metadata.items():
            print(f"{key}: {value}")

        print("\nPIPELINE STATUS")
        print("Imputer fitted: True")
        print("Isolation Forest fitted: True")
        print("Training completed successfully.")

    finally:
        db.close()


def test_train_rejects_unknown_feature_pipeline_version():
    db = SessionLocal()

    try:
        with pytest.raises(
            ValueError,
            match="No feature snapshots found",
        ):
            ModelTrainingService.train(
                db=db,
                as_of=AS_OF,
                feature_pipeline_version="unknown_version",
            )

    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))


import json

import numpy as np
import pandas as pd
import pytest

from sklearn.utils.validation import check_is_fitted

from app.anomaly_detection.feature_preparation_service import (
    MODEL_FEATURE_COLUMNS,
)
from app.anomaly_detection.isolation_forest_service import (
    IsolationForestService,
)
from app.anomaly_detection.model_persistence_service import (
    ModelPersistenceService,
)


def create_training_result():
    feature_matrix = pd.DataFrame(
        {
            feature: [10.0, 20.0, 30.0, 40.0]
            for feature in MODEL_FEATURE_COLUMNS
        }
    )

    feature_matrix.loc[
        0,
        "average_transaction_amount_30d",
    ] = np.nan

    pipeline = IsolationForestService.create_pipeline()
    pipeline.fit(feature_matrix)

    metadata = {
        "model_version": IsolationForestService.MODEL_VERSION,
        "feature_pipeline_version": (
            IsolationForestService.FEATURE_PIPELINE_VERSION
        ),
        "training_as_of": "2026-10-31T17:00:00+00:00",
        "training_records": 4,
        "excluded_records": 0,
        "training_status": "completed",
    }

    return {
        "pipeline": pipeline,
        "metadata": metadata,
        "dataset_summary": {},
    }, feature_matrix


def test_save_and_load_model_successfully(tmp_path):
    training_result, feature_matrix = create_training_result()

    model_path = tmp_path / "isolation_forest.joblib"
    config_path = tmp_path / "model_config.json"

    save_result = ModelPersistenceService.save(
        training_result=training_result,
        model_path=model_path,
        config_path=config_path,
    )

    assert save_result["status"] == "saved"
    assert model_path.is_file()
    assert config_path.is_file()

    loaded_result = ModelPersistenceService.load(
        model_path=model_path,
        config_path=config_path,
    )

    assert loaded_result["status"] == "loaded"

    loaded_pipeline = loaded_result["pipeline"]

    check_is_fitted(
        loaded_pipeline.named_steps["imputer"]
    )

    check_is_fitted(
        loaded_pipeline.named_steps["model"]
    )

    assert (
        loaded_result["training_metadata"]["training_records"]
        == 4
    )

    print("\nMODEL PERSISTENCE RESULT")
    print("Model saved: True")
    print("Configuration saved: True")
    print("Model loaded: True")


def test_loaded_model_produces_same_predictions(tmp_path):
    training_result, feature_matrix = create_training_result()

    original_pipeline = training_result["pipeline"]

    original_predictions = original_pipeline.predict(
        feature_matrix
    )

    original_scores = original_pipeline.decision_function(
        feature_matrix
    )

    model_path = tmp_path / "isolation_forest.joblib"
    config_path = tmp_path / "model_config.json"

    ModelPersistenceService.save(
        training_result=training_result,
        model_path=model_path,
        config_path=config_path,
    )

    loaded_result = ModelPersistenceService.load(
        model_path=model_path,
        config_path=config_path,
    )

    loaded_pipeline = loaded_result["pipeline"]

    loaded_predictions = loaded_pipeline.predict(
        feature_matrix
    )

    loaded_scores = loaded_pipeline.decision_function(
        feature_matrix
    )

    np.testing.assert_array_equal(
        original_predictions,
        loaded_predictions,
    )

    np.testing.assert_allclose(
        original_scores,
        loaded_scores,
    )


def test_save_rejects_unfitted_pipeline():
    training_result, _ = create_training_result()

    training_result["pipeline"] = (
        IsolationForestService.create_pipeline()
    )

    with pytest.raises(
        ValueError,
        match="unfitted model pipeline",
    ):
        ModelPersistenceService.save(
            training_result=training_result,
        )


def test_save_rejects_incompatible_model_version():
    training_result, _ = create_training_result()

    training_result["metadata"]["model_version"] = (
        "unknown_model_version"
    )

    with pytest.raises(
        ValueError,
        match="model version",
    ):
        ModelPersistenceService.save(
            training_result=training_result,
        )


def test_load_rejects_missing_model_file(tmp_path):
    config_path = tmp_path / "model_config.json"

    config_path.write_text(
        json.dumps({}),
        encoding="utf-8",
    )

    with pytest.raises(
        FileNotFoundError,
        match="Model artifact not found",
    ):
        ModelPersistenceService.load(
            model_path=tmp_path / "missing.joblib",
            config_path=config_path,
        )


def test_load_rejects_incompatible_model_configuration(tmp_path):
    training_result, _ = create_training_result()

    model_path = tmp_path / "isolation_forest.joblib"
    config_path = tmp_path / "model_config.json"

    ModelPersistenceService.save(
        training_result=training_result,
        model_path=model_path,
        config_path=config_path,
    )

    with config_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        configuration = json.load(file)

    configuration["model_configuration"]["model_version"] = (
        "unknown_model_version"
    )

    with config_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(configuration, file)

    with pytest.raises(
        ValueError,
        match="model version is not supported",
    ):
        ModelPersistenceService.load(
            model_path=model_path,
            config_path=config_path,
        )


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))

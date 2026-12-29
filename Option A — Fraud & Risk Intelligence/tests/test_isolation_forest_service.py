import numpy as np
import pandas as pd
import pytest

from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from app.anomaly_detection.feature_preparation_service import (
    MODEL_FEATURE_COLUMNS,
)
from app.anomaly_detection.isolation_forest_service import (
    IsolationForestService,
)


def create_feature_matrix():
    return pd.DataFrame(
        {
            feature: [10.0, 20.0, 30.0]
            for feature in MODEL_FEATURE_COLUMNS
        }
    )


def test_create_pipeline_returns_sklearn_pipeline():
    pipeline = IsolationForestService.create_pipeline()

    assert isinstance(pipeline, Pipeline)
    assert list(pipeline.named_steps.keys()) == [
        "imputer",
        "model",
    ]

    print("Pipeline created successfully.")


def test_pipeline_uses_median_imputer_with_indicators():
    pipeline = IsolationForestService.create_pipeline()

    imputer = pipeline.named_steps["imputer"]

    assert isinstance(imputer, SimpleImputer)
    assert imputer.strategy == "median"
    assert imputer.add_indicator is True
    assert imputer.keep_empty_features is True


def test_pipeline_uses_expected_isolation_forest_parameters():
    pipeline = IsolationForestService.create_pipeline()

    model = pipeline.named_steps["model"]

    assert isinstance(model, IsolationForest)

    assert model.n_estimators == 200
    assert model.max_samples == "auto"
    assert model.contamination == "auto"
    assert model.random_state == 42
    assert model.n_jobs == -1


def test_pipeline_is_initially_unfitted():
    pipeline = IsolationForestService.create_pipeline()

    assert not hasattr(
        pipeline.named_steps["imputer"],
        "statistics_",
    )

    assert not hasattr(
        pipeline.named_steps["model"],
        "estimators_",
    )


def test_validate_feature_matrix_accepts_valid_input():
    feature_matrix = create_feature_matrix()

    result = IsolationForestService.validate_feature_matrix(
        feature_matrix
    )

    assert list(result.columns) == list(MODEL_FEATURE_COLUMNS)
    assert result.shape == (3, 7)
    assert result is not feature_matrix

    pd.testing.assert_frame_equal(result, feature_matrix)


def test_validate_feature_matrix_allows_nan_values():
    feature_matrix = create_feature_matrix()

    feature_matrix.loc[
        0,
        "average_transaction_amount_30d",
    ] = np.nan

    result = IsolationForestService.validate_feature_matrix(
        feature_matrix
    )

    assert pd.isna(
        result.loc[0, "average_transaction_amount_30d"]
    )


def test_validate_feature_matrix_rejects_missing_columns():
    feature_matrix = create_feature_matrix()

    feature_matrix = feature_matrix.drop(
        columns=["distinct_ip_count_30d"]
    )

    with pytest.raises(ValueError):
        IsolationForestService.validate_feature_matrix(
            feature_matrix
        )


def test_validate_feature_matrix_rejects_wrong_column_order():
    feature_matrix = create_feature_matrix()

    feature_matrix = feature_matrix.loc[
        :,
        list(reversed(MODEL_FEATURE_COLUMNS)),
    ]

    with pytest.raises(ValueError):
        IsolationForestService.validate_feature_matrix(
            feature_matrix
        )


def test_validate_feature_matrix_rejects_negative_values():
    feature_matrix = create_feature_matrix()

    feature_matrix.loc[
        0,
        "transaction_count_7d",
    ] = -1

    with pytest.raises(ValueError):
        IsolationForestService.validate_feature_matrix(
            feature_matrix
        )


def test_validate_feature_matrix_rejects_infinite_values():
    feature_matrix = create_feature_matrix()

    feature_matrix.loc[
        0,
        "average_transaction_amount_30d",
    ] = np.inf

    with pytest.raises(ValueError):
        IsolationForestService.validate_feature_matrix(
            feature_matrix
        )


def test_validate_feature_matrix_rejects_boolean_values():
    feature_matrix = create_feature_matrix()

    feature_matrix["transaction_count_7d"] = [
        True,
        False,
        True,
    ]

    with pytest.raises(ValueError):
        IsolationForestService.validate_feature_matrix(
            feature_matrix
        )


def test_validate_feature_matrix_rejects_non_numeric_values():
    feature_matrix = create_feature_matrix()

    feature_matrix["transaction_count_7d"] = [
        10,
        "invalid",
        30,
    ]

    with pytest.raises(ValueError):
        IsolationForestService.validate_feature_matrix(
            feature_matrix
        )


def test_validate_feature_matrix_rejects_empty_dataframe():
    feature_matrix = pd.DataFrame(
        columns=MODEL_FEATURE_COLUMNS
    )

    with pytest.raises(ValueError):
        IsolationForestService.validate_feature_matrix(
            feature_matrix
        )


def test_get_model_configuration():
    configuration = (
        IsolationForestService.get_model_configuration()
    )

    assert configuration["model_version"] == "iforest_v1.0"
    assert (
        configuration["feature_pipeline_version"]
        == "feature_pipeline_v1.0"
    )
    assert configuration["algorithm"] == "IsolationForest"

    assert configuration["feature_columns"] == list(
        MODEL_FEATURE_COLUMNS
    )

    assert configuration["source_feature_count"] == 8
    assert configuration["model_feature_count"] == 7

    assert configuration["excluded_features"] == [
        "new_device_count_7d"
    ]

    assert (
        configuration["preprocessing"]["strategy"]
        == "median"
    )

    assert (
        configuration["model_parameters"]["random_state"]
        == 42
    )


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
import numpy as np
import pandas as pd
import pytest

from app.anomaly_detection.feature_preparation_service import (
    FEATURE_COLUMNS,
    MODEL_FEATURE_COLUMNS,
    EXCLUDED_FEATURES,
    FeaturePreparationService,
)


def create_snapshot(
    customer_id="CUST001",
    insufficient_feature=None,
    no_transactions=False,
):
    features = {
        "transaction_count_7d": 3,
        "transaction_count_30d": 10,
        "average_transaction_amount_30d": 150000,
        "max_transaction_amount_30d": 300000,
        "failed_login_count_7d": 1,
        "distinct_devices_30d": 2,
        "new_device_count_7d": 1,
        "distinct_ip_count_30d": 2,
    }

    statuses = {
        feature: "complete"
        for feature in FEATURE_COLUMNS
    }

    if no_transactions:
        features["transaction_count_7d"] = 0
        features["transaction_count_30d"] = 0
        features["average_transaction_amount_30d"] = None
        features["max_transaction_amount_30d"] = None

        statuses["transaction_count_7d"] = "no_transactions"
        statuses["transaction_count_30d"] = "no_transactions"
        statuses["average_transaction_amount_30d"] = "no_transactions"
        statuses["max_transaction_amount_30d"] = "no_transactions"

    if insufficient_feature:
        statuses[insufficient_feature] = "insufficient_history"

    return {
        "customer_id": customer_id,
        "features": features,
        "feature_status": statuses,
    }


def test_feature_selection():
    snapshots = [
        create_snapshot("CUST001"),
        create_snapshot("CUST002"),
    ]

    result = FeaturePreparationService.prepare_feature_dataset(
        snapshots
    )

    assert len(result["eligible"]) == 2
    assert len(result["excluded"]) == 0

    assert list(result["eligible"].columns) == [
        "customer_id",
        *MODEL_FEATURE_COLUMNS,
    ]

    assert len(FEATURE_COLUMNS) == 8
    assert len(MODEL_FEATURE_COLUMNS) == 7
    assert EXCLUDED_FEATURES == {"new_device_count_7d"}


def test_insufficient_history_in_excluded_feature_does_not_exclude_customer():
    snapshots = [
        create_snapshot("CUST001"),
        create_snapshot(
            "CUST002",
            insufficient_feature="new_device_count_7d",
        ),
    ]

    result = FeaturePreparationService.prepare_feature_dataset(
        snapshots
    )

    assert len(result["eligible"]) == 2
    assert len(result["excluded"]) == 0

    eligible_ids = set(result["eligible"]["customer_id"])

    assert eligible_ids == {"CUST001", "CUST002"}


def test_insufficient_history_in_model_feature_excludes_customer():
    snapshots = [
        create_snapshot("CUST001"),
        create_snapshot(
            "CUST002",
            insufficient_feature="transaction_count_7d",
        ),
    ]

    result = FeaturePreparationService.prepare_feature_dataset(
        snapshots
    )

    assert len(result["eligible"]) == 1
    assert len(result["excluded"]) == 1

    assert result["eligible"].iloc[0]["customer_id"] == "CUST001"
    assert result["excluded"][0]["customer_id"] == "CUST002"

    assert (
        "transaction_count_7d"
        in result["excluded"][0]["insufficient_features"]
    )


def test_no_transactions_customer_remains_eligible():
    snapshot = create_snapshot(
        "CUST001",
        no_transactions=True,
    )

    result = FeaturePreparationService.prepare_feature_dataset(
        [snapshot]
    )

    assert len(result["eligible"]) == 1
    assert result["excluded"] == []

    row = result["eligible"].iloc[0]

    assert row["transaction_count_7d"] == 0
    assert row["transaction_count_30d"] == 0
    assert pd.isna(row["average_transaction_amount_30d"])
    assert pd.isna(row["max_transaction_amount_30d"])


def test_missing_count_feature_is_rejected():
    snapshot = create_snapshot("CUST001")
    snapshot["features"]["transaction_count_7d"] = None

    with pytest.raises(ValueError):
        FeaturePreparationService.prepare_feature_dataset(
            [snapshot]
        )


def test_negative_feature_is_rejected():
    snapshot = create_snapshot("CUST001")
    snapshot["features"]["transaction_count_7d"] = -1

    with pytest.raises(ValueError):
        FeaturePreparationService.prepare_feature_dataset(
            [snapshot]
        )


def test_duplicate_customer_snapshot_is_rejected():
    snapshots = [
        create_snapshot("CUST001"),
        create_snapshot("CUST001"),
    ]

    with pytest.raises(ValueError):
        FeaturePreparationService.prepare_feature_dataset(
            snapshots
        )


def test_unknown_feature_status_is_rejected():
    snapshot = create_snapshot("CUST001")
    snapshot["feature_status"]["transaction_count_7d"] = "unknown_status"

    with pytest.raises(ValueError):
        FeaturePreparationService.prepare_feature_dataset(
            [snapshot]
        )


def test_feature_matrix_contains_only_model_features():
    snapshots = [create_snapshot("CUST001")]

    result = FeaturePreparationService.prepare_feature_dataset(
        snapshots
    )

    matrix = FeaturePreparationService.create_feature_matrix(
        result["eligible"]
    )

    assert list(matrix.columns) == list(MODEL_FEATURE_COLUMNS)
    assert len(matrix.columns) == 7
    assert "customer_id" not in matrix.columns
    assert "new_device_count_7d" not in matrix.columns


def test_median_imputer_preserves_missing_value_information():
    dataframe = pd.DataFrame(
        {
            feature: [10.0, 20.0]
            for feature in MODEL_FEATURE_COLUMNS
        }
    )

    dataframe.loc[0, "average_transaction_amount_30d"] = np.nan

    imputer = FeaturePreparationService.create_feature_imputer()
    transformed = imputer.fit_transform(dataframe)

    assert transformed.shape[0] == 2
    assert transformed.shape[1] > len(MODEL_FEATURE_COLUMNS)
    assert np.isfinite(transformed).all()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
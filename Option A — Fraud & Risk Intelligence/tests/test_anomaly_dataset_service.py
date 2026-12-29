from datetime import datetime, timezone

from app.database.connection import SessionLocal
from app.anomaly_detection.anomaly_dataset_service import (
    AnomalyDatasetService,
    FEATURE_PIPELINE_VERSION,
)
from app.anomaly_detection.feature_preparation_service import (
    MODEL_FEATURE_COLUMNS,
    EXCLUDED_FEATURES,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)


def test_load_feature_snapshots():
    db = SessionLocal()

    try:
        snapshots = AnomalyDatasetService.load_feature_snapshots(
            db=db,
            as_of=AS_OF,
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        )

        assert len(snapshots) == 300

        customer_ids = [
            snapshot["customer_id"]
            for snapshot in snapshots
        ]

        assert len(customer_ids) == len(set(customer_ids))

        print(f"Feature snapshots loaded: {len(snapshots)}")
        print("All customer IDs are unique.")

    finally:
        db.close()


def test_build_anomaly_dataset():
    db = SessionLocal()

    try:
        result = AnomalyDatasetService.build_dataset(
            db=db,
            as_of=AS_OF,
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        )

        eligible = result["eligible"]
        excluded = result["excluded"]
        feature_matrix = result["feature_matrix"]

        assert result["records_read"] == 300
        assert len(eligible) + len(excluded) == 300

        # Isolation Forest uses seven selected features.
        assert feature_matrix.shape[1] == 7
        assert list(feature_matrix.columns) == list(MODEL_FEATURE_COLUMNS)
        assert "customer_id" not in feature_matrix.columns

        # The source feature remains in feature engineering,
        # but is excluded from Isolation Forest input.
        assert "new_device_count_7d" in EXCLUDED_FEATURES
        assert "new_device_count_7d" not in feature_matrix.columns

        assert result["model_feature_columns"] == list(MODEL_FEATURE_COLUMNS)
        assert result["excluded_features"] == sorted(EXCLUDED_FEATURES)

        assert result["as_of"] == AS_OF
        assert (
            result["feature_pipeline_version"]
            == FEATURE_PIPELINE_VERSION
        )

        eligible_ids = set(eligible["customer_id"])
        excluded_ids = {
            record["customer_id"]
            for record in excluded
        }

        assert eligible_ids.isdisjoint(excluded_ids)
        assert len(eligible_ids | excluded_ids) == 300

        # All 300 customers should remain eligible because
        # their only insufficient feature is excluded from the model.
        assert len(eligible) == 300
        assert len(excluded) == 0

        print(f"Records read: {result['records_read']}")
        print(f"Eligible customers: {len(eligible)}")
        print(f"Excluded customers: {len(excluded)}")
        print(f"Feature matrix shape: {feature_matrix.shape}")
        print(f"Model features: {result['model_feature_columns']}")
        print(f"Excluded features: {result['excluded_features']}")
        print(f"Feature pipeline: {result['feature_pipeline_version']}")

        print("\nDATASET PREPARATION SUMMARY")
        for key, value in result["summary"].items():
            print(f"{key}: {value}")

    finally:
        db.close()


def test_naive_as_of_is_rejected():
    db = SessionLocal()

    try:
        naive_as_of = datetime(2026, 10, 31, 17, 0, 0)

        try:
            AnomalyDatasetService.build_dataset(
                db=db,
                as_of=naive_as_of,
            )
        except ValueError:
            pass
        else:
            raise AssertionError(
                "Naive as_of should be rejected."
            )

    finally:
        db.close()


def test_unknown_pipeline_version_returns_no_data():
    db = SessionLocal()

    try:
        try:
            AnomalyDatasetService.build_dataset(
                db=db,
                as_of=AS_OF,
                feature_pipeline_version="unknown_version",
            )
        except ValueError as error:
            assert "No feature snapshots found" in str(error)
        else:
            raise AssertionError(
                "Unknown pipeline version should not return a dataset."
            )

    finally:
        db.close()


if __name__ == "__main__":
    test_load_feature_snapshots()
    test_build_anomaly_dataset()
    test_naive_as_of_is_rejected()
    test_unknown_pipeline_version_returns_no_data()

    print("\nALL ANOMALY DATASET TESTS PASSED")
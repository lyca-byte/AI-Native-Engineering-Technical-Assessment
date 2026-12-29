import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.feature_engineering.feature_aggregation_service import (
    FeatureAggregationService,
)
from app.feature_engineering.feature_persistence_service import (
    FeaturePersistenceService,
)
from app.models import CustomerFeature, CustomerProfile


UTC = timezone.utc

AS_OF = datetime(2026, 10, 15, 17, 0, 0, tzinfo=UTC)

FEATURES = {
    "transaction_count_7d": 2,
    "transaction_count_30d": 3,
    "average_transaction_amount_30d": Decimal("200000.00"),
    "max_transaction_amount_30d": Decimal("300000.00"),
    "failed_login_count_7d": 2,
    "distinct_devices_30d": 3,
    "new_device_count_7d": 2,
    "distinct_ip_count_30d": 3,
}

FEATURE_STATUS = {
    feature_name: "complete"
    for feature_name in FeatureAggregationService.FEATURE_NAMES
}


def create_customer():
    return CustomerProfile(
        customer_id="CUST-PERSIST-001",
        full_name="Test Customer",
        email="test.customer@example.com",
        phone_number="081234567890",
        registration_date=datetime(
            2026, 9, 1, 17, 0, 0,
            tzinfo=UTC,
        ),
        account_status="Active",
        legacy_blocked=False,
    )


def create_feature_result(
    as_of=AS_OF,
    features=None,
):
    return {
        "customer_id": "CUST-PERSIST-001",
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "features": (
            FEATURES.copy() if features is None else features
        ),
        "feature_status": FEATURE_STATUS.copy(),
    }


def run_tests():
    print("STARTING FEATURE PERSISTENCE SERVICE TEST")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_feature_persistence.db"

        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(
            dbapi_connection,
            connection_record,
        ):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(bind=engine)

        TestSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine,
        )

        db = TestSessionLocal()

        try:
            # --------------------------------------------------
            # TEST DATA SETUP
            # --------------------------------------------------

            db.add(create_customer())
            db.commit()

            print("\nTEST DATA SETUP")
            print("One customer created.")
            print("Feature database tables created.")

            # --------------------------------------------------
            # TEST 1: INSERT NEW FEATURE SNAPSHOT
            # --------------------------------------------------

            print("\nTEST 1: INSERT NEW FEATURE SNAPSHOT")

            result = FeaturePersistenceService.persist_features(
                db,
                create_feature_result(),
            )

            assert result["action"] == "inserted"
            assert result["customer_id"] == "CUST-PERSIST-001"
            assert result["feature_pipeline_version"] == (
                "feature_pipeline_v1.0"
            )

            print("New feature snapshot inserted.")
            print(f"Snapshot ID: {result['id']}")

            # --------------------------------------------------
            # TEST 2: VERIFY PERSISTED FEATURE VALUES
            # --------------------------------------------------

            print("\nTEST 2: VERIFY PERSISTED FEATURE VALUES")

            snapshot = db.get(CustomerFeature, result["id"])

            assert snapshot is not None
            assert len(snapshot.features) == 8
            assert len(snapshot.feature_status) == 8

            assert snapshot.features["transaction_count_7d"] == 2
            assert snapshot.features["distinct_devices_30d"] == 3
            assert (
                snapshot.features["average_transaction_amount_30d"]
                == 200000.0
            )

            assert all(
                status == "complete"
                for status in snapshot.feature_status.values()
            )

            print("All eight feature values persisted.")
            print("All eight feature statuses persisted.")
            print("Decimal values converted to JSON-compatible numbers.")

            # --------------------------------------------------
            # TEST 3: IDEMPOTENT PERSISTENCE
            # --------------------------------------------------

            print("\nTEST 3: IDEMPOTENT PERSISTENCE")

            repeated_result = (
                FeaturePersistenceService.persist_features(
                    db,
                    create_feature_result(),
                )
            )

            snapshot_count = db.scalar(
                select(func.count()).select_from(CustomerFeature)
            )

            assert repeated_result["action"] == "updated"
            assert repeated_result["id"] == result["id"]
            assert snapshot_count == 1

            print("Repeated snapshot updated instead of duplicated.")
            print(f"Snapshot count: {snapshot_count}")

            # --------------------------------------------------
            # TEST 4: UPDATE EXISTING FEATURE VALUES
            # --------------------------------------------------

            print("\nTEST 4: UPDATE EXISTING FEATURE VALUES")

            updated_features = FEATURES.copy()
            updated_features["transaction_count_7d"] = 4

            updated_result = (
                FeaturePersistenceService.persist_features(
                    db,
                    create_feature_result(features=updated_features),
                )
            )

            updated_snapshot = db.get(
                CustomerFeature,
                updated_result["id"],
            )

            assert updated_result["action"] == "updated"
            assert (
                updated_snapshot.features["transaction_count_7d"] == 4
            )

            print("Existing feature values updated correctly.")

            # --------------------------------------------------
            # TEST 5: DIFFERENT AS_OF CREATES NEW SNAPSHOT
            # --------------------------------------------------

            print("\nTEST 5: DIFFERENT AS_OF CREATES NEW SNAPSHOT")

            next_as_of = AS_OF + timedelta(days=1)

            next_result = FeaturePersistenceService.persist_features(
                db,
                create_feature_result(as_of=next_as_of),
            )

            snapshot_count = db.scalar(
                select(func.count()).select_from(CustomerFeature)
            )

            assert next_result["action"] == "inserted"
            assert snapshot_count == 2

            print("New as_of created a separate snapshot.")
            print(f"Snapshot count: {snapshot_count}")

            # --------------------------------------------------
            # TEST 6: UNKNOWN CUSTOMER
            # --------------------------------------------------

            print("\nTEST 6: UNKNOWN CUSTOMER")

            unknown_result = create_feature_result()
            unknown_result["customer_id"] = "CUST-UNKNOWN"

            try:
                FeaturePersistenceService.persist_features(
                    db,
                    unknown_result,
                )
                raise AssertionError(
                    "Unknown customer should be rejected."
                )
            except ValueError:
                print("Unknown customer correctly rejected.")

            # --------------------------------------------------
            # TEST 7: NAIVE DATETIME REJECTION
            # --------------------------------------------------

            print("\nTEST 7: NAIVE DATETIME REJECTION")

            invalid_time_result = create_feature_result(
                as_of=datetime(2026, 10, 15, 17, 0, 0)
            )

            try:
                FeaturePersistenceService.persist_features(
                    db,
                    invalid_time_result,
                )
                raise AssertionError(
                    "Naive datetime should be rejected."
                )
            except ValueError:
                print("Naive as_of correctly rejected.")

            # --------------------------------------------------
            # TEST 8: INCOMPLETE FEATURE VALIDATION
            # --------------------------------------------------

            print("\nTEST 8: INCOMPLETE FEATURE VALIDATION")

            incomplete_result = create_feature_result()
            incomplete_result["features"].pop(
                "new_device_count_7d"
            )

            try:
                FeaturePersistenceService.persist_features(
                    db,
                    incomplete_result,
                )
                raise AssertionError(
                    "Incomplete features should be rejected."
                )
            except ValueError:
                print("Incomplete feature set correctly rejected.")

            # --------------------------------------------------
            # TEST 9: FEATURE METADATA
            # --------------------------------------------------

            print("\nTEST 9: FEATURE METADATA")

            final_snapshot = db.get(
                CustomerFeature,
                result["id"],
            )

            assert final_snapshot.customer_id == "CUST-PERSIST-001"
            assert final_snapshot.feature_pipeline_version == (
                "feature_pipeline_v1.0"
            )
            assert final_snapshot.created_at is not None
            assert final_snapshot.updated_at is not None

            print("Customer ID verified.")
            print("Pipeline version verified.")
            print("Creation and update timestamps verified.")

            print("\nALL FEATURE PERSISTENCE TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()

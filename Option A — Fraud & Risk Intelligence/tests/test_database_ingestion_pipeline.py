
import tempfile
from pathlib import Path

import pandas as pd

from sqlalchemy import create_engine, event, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.database.base import Base
from app.models import (
    CustomerProfile,
    Device,
    LoginEvent,
    Transaction,
    ReviewedOutcome,
    IngestionBatch,
    CustomerFeature,
    InvestigationReview,
)
import app.services.data_ingestion_service as ingestion_service


def create_test_csvs(processed_dir):
    """Create small synthetic CSV files for integration testing."""

    datasets = {
        "customer_profiles_cleaned.csv": [
            {
                "customer_id": "CUST-TEST-001",
                "full_name": "Test Customer",
                "email": "test@example.com",
                "phone_number": "081234567890",
                "registration_date": "2026-09-01T00:00:00Z",
                "account_status": "Active",
                "legacy_blocked": False,
            }
        ],
        "devices_cleaned.csv": [
            {
                "device_id": "DEV-TEST-001",
                "device_type": "Smartphone",
                "operating_system": "Android",
                "browser": "Chrome",
                "first_seen_at": "2026-09-01T00:00:00Z",
            }
        ],
        "login_events_cleaned.csv": [
            {
                "event_id": "LOGIN-TEST-001",
                "customer_id": "CUST-TEST-001",
                "device_id": "DEV-TEST-001",
                "event_timestamp": "2026-09-02T08:00:00Z",
                "ip_address": "192.0.2.10",
                "location": "Bandung",
                "login_status": "Success",
            }
        ],
        "transactions_cleaned.csv": [
            {
                "transaction_id": "TRX-TEST-001",
                "customer_id": "CUST-TEST-001",
                "device_id": "DEV-TEST-001",
                "transaction_timestamp": "2026-09-02T09:00:00Z",
                "amount": "150000.00",
                "transaction_type": "Transfer",
                "transaction_status": "Success",
                "merchant_id": "MERCHANT-TEST-001",
            }
        ],
        "reviewed_outcomes_cleaned.csv": [
            {
                "review_id": "REVIEW-TEST-001",
                "customer_id": "CUST-TEST-001",
                "review_timestamp": "2026-11-05T08:00:00Z",
                "outcome": "confirmed_legitimate",
                "analyst_note": "Integration test record",
            }
        ],
    }

    for filename, records in datasets.items():
        dataframe = pd.DataFrame(records)
        dataframe.to_csv(
            processed_dir / filename,
            index=False,
        )


def test_database_ingestion_pipeline():
    print("\nSTARTING DATABASE & INGESTION PIPELINE TEST")
    print("=" * 60)

    original_processed_dir = settings.PROCESSED_DATA_DIR
    original_quarantine_dir = settings.QUARANTINE_DATA_DIR
    original_session_local = ingestion_service.SessionLocal

    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary_path = Path(temporary_directory)

        processed_dir = temporary_path / "processed"
        quarantine_dir = temporary_path / "quarantine"
        database_path = temporary_path / "risklens_test.db"

        processed_dir.mkdir()
        quarantine_dir.mkdir()

        settings.PROCESSED_DATA_DIR = processed_dir
        settings.QUARANTINE_DATA_DIR = quarantine_dir

        test_engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
            echo=False,
        )

        @event.listens_for(test_engine, "connect")
        def enable_foreign_keys(
            dbapi_connection,
            connection_record,
        ):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        TestSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=test_engine,
        )

        ingestion_service.SessionLocal = TestSessionLocal

        try:
            # --------------------------------------------------
            # TEST 1: DATABASE TABLE CREATION
            # --------------------------------------------------
            print("\nTEST 1: DATABASE TABLE CREATION")

            Base.metadata.create_all(bind=test_engine)

            table_names = set(
                inspect(test_engine).get_table_names()
            )

            expected_tables = {
            "customer_profiles",
            "devices",
            "login_events",
            "transactions",
            "reviewed_outcomes",
            "ingestion_batches",
            "customer_features",
            "investigation_reviews",}

            assert table_names == expected_tables

            print("Tables created:", len(table_names))
            print("All eight expected tables exist.")

            # --------------------------------------------------
            # TEST 2: FOREIGN KEY ENFORCEMENT
            # --------------------------------------------------
            print("\nTEST 2: FOREIGN KEY ENFORCEMENT")

            with test_engine.connect() as connection:
                foreign_key_status = connection.exec_driver_sql(
                    "PRAGMA foreign_keys"
                ).scalar_one()

            assert foreign_key_status == 1

            db = TestSessionLocal()

            try:
                invalid_login = LoginEvent(
                    event_id="LOGIN-INVALID-001",
                    customer_id="CUSTOMER-DOES-NOT-EXIST",
                    device_id="DEVICE-DOES-NOT-EXIST",
                    event_timestamp=pd.Timestamp(
                        "2026-09-02T08:00:00Z"
                    ).to_pydatetime(),
                    ip_address="192.0.2.20",
                    location="Bandung",
                    login_status="Success",
                )

                db.add(invalid_login)

                try:
                    db.commit()
                    raise AssertionError(
                        "Foreign key constraint was not enforced."
                    )
                except IntegrityError:
                    db.rollback()
                    print(
                        "Invalid foreign key references were rejected."
                    )

            finally:
                db.close()

            # --------------------------------------------------
            # TEST 3: CREATE TEST DATA
            # --------------------------------------------------
            print("\nTEST 3: CREATE TEST DATA")

            create_test_csvs(processed_dir)

            print("Five test CSV files created.")
            print("Each dataset contains one record.")

            # --------------------------------------------------
            # TEST 4: FIRST INGESTION
            # --------------------------------------------------
            print("\nTEST 4: FIRST INGESTION")

            first_results = ingestion_service.ingest_all_datasets()

            db = TestSessionLocal()

            try:
                for dataset_name, result in first_results.items():
                    print(
                        f"{dataset_name}: "
                        f"accepted={result['records_inserted']}, "
                        f"duplicates={result['duplicates_skipped']}, "
                        f"status={result['status']}"
                    )

                    assert result["records_read"] == 1
                    assert result["records_inserted"] == 1
                    assert result["duplicates_skipped"] == 0
                    assert result["conflicts_quarantined"] == 0
                    assert result["status"] == "completed"

                expected_models = {
                    "customer_profiles": CustomerProfile,
                    "devices": Device,
                    "login_events": LoginEvent,
                    "transactions": Transaction,
                    "reviewed_outcomes": ReviewedOutcome,
                }

                for dataset_name, model in expected_models.items():
                    record_count = db.scalar(
                        select(func.count()).select_from(model)
                    )
                    assert record_count == 1

                print("Five records successfully inserted.")

            finally:
                db.close()

            # --------------------------------------------------
            # TEST 5: SECOND INGESTION / IDEMPOTENCY
            # --------------------------------------------------
            print("\nTEST 5: SECOND INGESTION / IDEMPOTENCY")

            second_results = ingestion_service.ingest_all_datasets()

            db = TestSessionLocal()

            try:
                for dataset_name, result in second_results.items():
                    print(
                        f"{dataset_name}: "
                        f"accepted={result['records_inserted']}, "
                        f"duplicates={result['duplicates_skipped']}, "
                        f"status={result['status']}"
                    )

                    assert result["records_read"] == 1
                    assert result["records_inserted"] == 0
                    assert result["duplicates_skipped"] == 1
                    assert result["conflicts_quarantined"] == 0
                    assert result["status"] == "completed"

                for model in expected_models.values():
                    record_count = db.scalar(
                        select(func.count()).select_from(model)
                    )
                    assert record_count == 1

                print("No additional operational records were inserted.")

            finally:
                db.close()

            # --------------------------------------------------
            # TEST 6: CONFLICT DETECTION AND QUARANTINE
            # --------------------------------------------------
            print("\nTEST 6: CONFLICT DETECTION AND QUARANTINE")

            customer_csv = (
                processed_dir / "customer_profiles_cleaned.csv"
            )

            conflicting_customer = {
                "customer_id": "CUST-TEST-001",
                "full_name": "Modified Test Customer",
                "email": "test@example.com",
                "phone_number": "081234567890",
                "registration_date": "2026-09-01T00:00:00Z",
                "account_status": "Active",
                "legacy_blocked": False,
            }

            pd.DataFrame([conflicting_customer]).to_csv(
                customer_csv,
                index=False,
            )

            conflict_result = ingestion_service.ingest_dataset(
                "customer_profiles"
            )

            print(
                "Conflicts quarantined:",
                conflict_result["conflicts_quarantined"],
            )
            print("Batch status:", conflict_result["status"])

            assert conflict_result["records_read"] == 1
            assert conflict_result["records_inserted"] == 0
            assert conflict_result["duplicates_skipped"] == 0
            assert conflict_result["conflicts_quarantined"] == 1
            assert conflict_result["status"] == "completed"

            conflict_file = (
                quarantine_dir
                / "ingestion_conflicts_customer_profiles.csv"
            )

            assert conflict_file.exists()

            quarantine_dataframe = pd.read_csv(conflict_file)

            assert len(quarantine_dataframe) == 1
            assert (
                quarantine_dataframe.iloc[0]["source_record_id"]
                == "CUST-TEST-001"
            )

            db = TestSessionLocal()

            try:
                existing_customer = db.get(
                    CustomerProfile,
                    "CUST-TEST-001",
                )

                assert existing_customer is not None

                assert (
                    existing_customer.full_name
                    == "Test Customer"
                )

                print("Conflicting record was quarantined.")
                print("Original database record remained unchanged.")

            finally:
                db.close()

            # --------------------------------------------------
            # TEST 7: BATCH HISTORY
            # --------------------------------------------------
            print("\nTEST 7: BATCH HISTORY")

            db = TestSessionLocal()

            try:
                total_batches = db.scalar(
                    select(func.count()).select_from(IngestionBatch)
                )

                completed_batches = db.scalar(
                    select(func.count())
                    .select_from(IngestionBatch)
                    .where(IngestionBatch.status == "completed")
                )

                failed_batches = db.scalar(
                    select(func.count())
                    .select_from(IngestionBatch)
                    .where(IngestionBatch.status == "failed")
                )

                print("Total batches:", total_batches)
                print("Completed batches:", completed_batches)
                print("Failed batches:", failed_batches)

                # Five first-run batches, five second-run batches,
                # and one conflict-test batch.
                assert total_batches == 11
                assert completed_batches == 11
                assert failed_batches == 0

            finally:
                db.close()

            print("\nALL DATABASE & INGESTION PIPELINE TESTS PASSED")

        finally:
            ingestion_service.SessionLocal = original_session_local
            settings.PROCESSED_DATA_DIR = original_processed_dir
            settings.QUARANTINE_DATA_DIR = original_quarantine_dir
            test_engine.dispose()


if __name__ == "__main__":
    test_database_ingestion_pipeline()

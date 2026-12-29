
import pandas as pd

from sqlalchemy import func, select

from app.core.config import settings
from app.database.connection import SessionLocal
from app.models import (
    CustomerProfile,
    Device,
    LoginEvent,
    Transaction,
    ReviewedOutcome,
    IngestionBatch,
)
from app.services.data_ingestion_service import ingest_all_datasets


MODEL_CONFIG = {
    "customer_profiles": CustomerProfile,
    "devices": Device,
    "login_events": LoginEvent,
    "transactions": Transaction,
    "reviewed_outcomes": ReviewedOutcome,
}


def test_ingestion_summary():
    print("\nSTARTING INGESTION SUMMARY TEST")
    print("=" * 55)

    # Get expected record counts from cleaned CSV files.
    expected_counts = {}

    for dataset_name in MODEL_CONFIG:
        csv_path = (
            settings.PROCESSED_DATA_DIR
            / f"{dataset_name}_cleaned.csv"
        )

        dataframe = pd.read_csv(csv_path)
        expected_counts[dataset_name] = len(dataframe)

    # Run ingestion and create five batch records.
    results = ingest_all_datasets()

    db = SessionLocal()

    try:
        print("\nINGESTION BATCH SUMMARIES")
        print("=" * 55)

        for dataset_name, model in MODEL_CONFIG.items():
            result = results[dataset_name]

            batch = db.get(
                IngestionBatch,
                result["batch_id"],
            )

            assert batch is not None

            expected_count = expected_counts[dataset_name]

            print(f"\nDataset: {dataset_name}")
            print(f"Batch ID: {batch.id}")
            print(f"Status: {batch.status}")
            print(f"Records read: {batch.records_read}")
            print(f"Records accepted: {batch.records_accepted}")
            print(f"Records rejected: {batch.records_rejected}")
            print(f"Records updated: {batch.records_updated}")
            print(f"Duplicates skipped: {batch.duplicates_skipped}")

            # Validate persisted batch information.
            assert batch.dataset_name == dataset_name
            assert batch.status == "completed"
            assert batch.completed_at is not None
            assert batch.records_read == expected_count

            # The current database already contains all source records.
            assert batch.records_accepted == 0
            assert batch.records_rejected == 0
            assert batch.records_updated == 0
            assert batch.duplicates_skipped == expected_count

            # Validate returned result.
            assert result["status"] == "completed"
            assert result["records_read"] == expected_count

        # Verify exactly five new batches were created by this run.
        batch_ids = [
            result["batch_id"]
            for result in results.values()
        ]

        assert len(batch_ids) == 5
        assert len(set(batch_ids)) == 5

        # Verify the operational record counts remain unchanged.
        print("\nDATABASE RECORD COUNTS")
        print("=" * 55)

        for dataset_name, model in MODEL_CONFIG.items():
            actual_count = db.scalar(
                select(func.count()).select_from(model)
            )

            print(f"{dataset_name}: {actual_count}")

            assert actual_count == expected_counts[dataset_name]

        print("\nBATCH HISTORY")
        print("=" * 55)

        total_batches = db.scalar(
            select(func.count()).select_from(IngestionBatch)
        )

        print("Total ingestion batches:", total_batches)

        assert total_batches >= 5

    finally:
        db.close()

    print("\nALL INGESTION SUMMARY TESTS PASSED")


if __name__ == "__main__":
    test_ingestion_summary()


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
)
from app.services.data_ingestion_service import ingest_all_datasets


MODEL_CONFIG = {
    "customer_profiles": CustomerProfile,
    "devices": Device,
    "login_events": LoginEvent,
    "transactions": Transaction,
    "reviewed_outcomes": ReviewedOutcome,
}


def get_expected_counts():
    """Read expected record counts from cleaned CSV files."""

    expected_counts = {}

    for dataset_name in MODEL_CONFIG:
        csv_path = (
            settings.PROCESSED_DATA_DIR
            / f"{dataset_name}_cleaned.csv"
        )

        dataframe = pd.read_csv(csv_path)

        expected_counts[dataset_name] = len(dataframe)

    return expected_counts


def get_database_counts():
    """Read actual record counts from database tables."""

    db = SessionLocal()

    try:
        database_counts = {}

        for dataset_name, model in MODEL_CONFIG.items():
            database_counts[dataset_name] = db.scalar(
                select(func.count()).select_from(model)
            )

        return database_counts

    finally:
        db.close()


def validate_idempotency_results(
    results,
    expected_counts,
    database_counts,
):
    """Validate ingestion results for an already populated database."""

    for dataset_name in MODEL_CONFIG:
        result = results[dataset_name]

        assert result["records_read"] == expected_counts[dataset_name]

        assert result["records_inserted"] == 0

        assert (
            result["duplicates_skipped"]
            == expected_counts[dataset_name]
        )

        assert result["conflicts_quarantined"] == 0

        assert (
            database_counts[dataset_name]
            == expected_counts[dataset_name]
        )


def test_idempotent_ingestion():
    print("\nSTARTING IDEMPOTENT INGESTION TEST")
    print("=" * 55)

    expected_counts = get_expected_counts()

    # First ingestion run.
    print("\nFIRST INGESTION RUN")
    print("=" * 55)

    first_results = ingest_all_datasets()
    first_database_counts = get_database_counts()

    for dataset_name in MODEL_CONFIG:
        print(f"\nDataset: {dataset_name}")
        print(f"Records read: {first_results[dataset_name]['records_read']}")
        print(f"Records inserted: {first_results[dataset_name]['records_inserted']}")
        print(f"Duplicates skipped: {first_results[dataset_name]['duplicates_skipped']}")
        print(f"Conflicts quarantined: {first_results[dataset_name]['conflicts_quarantined']}")
        print(f"Database records: {first_database_counts[dataset_name]}")

    validate_idempotency_results(
        first_results,
        expected_counts,
        first_database_counts,
    )

    # Second ingestion run.
    print("\nSECOND INGESTION RUN")
    print("=" * 55)

    second_results = ingest_all_datasets()
    second_database_counts = get_database_counts()

    for dataset_name in MODEL_CONFIG:
        print(f"\nDataset: {dataset_name}")
        print(f"Records read: {second_results[dataset_name]['records_read']}")
        print(f"Records inserted: {second_results[dataset_name]['records_inserted']}")
        print(f"Duplicates skipped: {second_results[dataset_name]['duplicates_skipped']}")
        print(f"Conflicts quarantined: {second_results[dataset_name]['conflicts_quarantined']}")
        print(f"Database records: {second_database_counts[dataset_name]}")

    validate_idempotency_results(
        second_results,
        expected_counts,
        second_database_counts,
    )

    # Verify database counts did not change between runs.
    assert first_database_counts == second_database_counts

    print("\nIDEMPOTENCY VERIFICATION")
    print("=" * 55)
    print("First run: all existing records recognized as duplicates.")
    print("Second run: all existing records recognized as duplicates.")
    print("Database record counts remained unchanged.")

    print("\nALL IDEMPOTENT INGESTION TESTS PASSED")


if __name__ == "__main__":
    test_idempotent_ingestion()

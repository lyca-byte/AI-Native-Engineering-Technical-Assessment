
from pathlib import Path

from app.services.data_validation_service import DataValidationService
from app.services.data_cleaning_service import DataCleaningService


def main():
    """Validate, clean, and save all raw datasets."""

    service = DataValidationService()

    cleaning_service = DataCleaningService(
        processed_dir="data/processed"
    )

    data_dir = Path("data/raw")

    source_id_columns = {
        "customer_profiles": "customer_id",
        "devices": "device_id",
        "login_events": "event_id",
        "transactions": "transaction_id",
        "reviewed_outcomes": "review_id",
    }

    # Load and normalize master datasets.
    raw_customers = service.load_csv(
        data_dir / "customer_profiles.csv",
        "customer_profiles",
    )

    customers = service.normalize_dataset(
        "customer_profiles",
        raw_customers,
    )

    raw_devices = service.load_csv(
        data_dir / "devices.csv",
        "devices",
    )

    devices = service.normalize_dataset(
        "devices",
        raw_devices,
    )

    processing_summaries = []

    for dataset_name, source_id_column in source_id_columns.items():
        source_file = f"{dataset_name}.csv"

        # Load original dataset.
        raw_df = service.load_csv(
            data_dir / source_file,
            dataset_name,
        )

        # Normalize identifiers and timestamps.
        normalized_df = service.normalize_dataset(
            dataset_name,
            raw_df,
        )

        # Validate record fields.
        validated_df = service.validate_record_fields(
            dataset_name=dataset_name,
            dataframe=normalized_df,
        )

        # Validate references.
        if dataset_name in {
            "login_events",
            "transactions",
            "reviewed_outcomes",
        }:
            validated_df = service.validate_references(
                dataset_name=dataset_name,
                dataframe=validated_df,
                customer_profiles=customers,
                devices=devices,
            )
        else:
            validated_df["reference_issues"] = [
                [] for _ in range(len(validated_df))
            ]

        # Detect duplicates.
        validated_df = service.validate_duplicates(
            dataset_name=dataset_name,
            dataframe=validated_df,
            source_id_column=source_id_column,
        )

        # Create cleaned dataset.
        cleaned_df, summary = (
            cleaning_service.create_cleaned_dataset(
                dataset_name=dataset_name,
                dataframe=validated_df,
            )
        )

        # Persist cleaned dataset.
        output_path = cleaning_service.save_cleaned_dataset(
            dataset_name=dataset_name,
            cleaned_dataframe=cleaned_df,
        )

        processing_summaries.append(summary)

        print(f"\n[{dataset_name}]")
        print(f"Records read: {summary['records_read']}")
        print(f"Records accepted: {summary['records_accepted']}")
        print(f"Records rejected: {summary['records_rejected']}")
        print(f"Duplicates skipped: {summary['duplicates_skipped']}")
        print(f"Output: {output_path}")

    # Print overall processing summary.
    print("\n" + "=" * 60)
    print("DATA CLEANING SUMMARY")
    print("=" * 60)

    for key in [
        "records_read",
        "records_accepted",
        "records_rejected",
        "duplicates_skipped",
    ]:
        total = sum(
            summary[key]
            for summary in processing_summaries
        )

        print(f"{key}: {total}")

    print("\nData cleaning completed.")


if __name__ == "__main__":
    main()

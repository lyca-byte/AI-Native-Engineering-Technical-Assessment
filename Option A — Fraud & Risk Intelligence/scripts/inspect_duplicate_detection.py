
from pathlib import Path

from app.services.data_validation_service import DataValidationService


def main():
    """Inspect duplicate records across all raw datasets."""

    service = DataValidationService()

    data_dir = Path("data/raw")

    datasets = {
        "customer_profiles": "customer_id",
        "devices": "device_id",
        "login_events": "event_id",
        "transactions": "transaction_id",
        "reviewed_outcomes": "review_id",
    }

    for dataset_name, source_id_column in datasets.items():
        source_file = f"{dataset_name}.csv"

        raw_df = service.load_csv(
            data_dir / source_file,
            dataset_name,
        )

        normalized_df = service.normalize_dataset(
            dataset_name,
            raw_df,
        )

        validated_df = service.validate_duplicates(
            dataset_name=dataset_name,
            dataframe=normalized_df,
            source_id_column=source_id_column,
        )

        print(f"\n[{dataset_name}]")
        print(f"Total records: {len(validated_df)}")

        print(
            f"Unique records: "
            f"{(validated_df['duplicate_status'] == 'unique').sum()}"
        )

        print(
            f"Identical duplicates: "
            f"{(validated_df['duplicate_status'] == 'identical_duplicate').sum()}"
        )

        print(
            f"Conflicting duplicates: "
            f"{(validated_df['duplicate_status'] == 'conflicting_duplicate').sum()}"
        )

        print(
            f"Missing source IDs: "
            f"{(validated_df['duplicate_status'] == 'missing_source_id').sum()}"
        )

        print(
            f"Records to skip: "
            f"{(validated_df['duplicate_action'] == 'skip').sum()}"
        )

        print(
            f"Records to quarantine: "
            f"{(validated_df['duplicate_action'] == 'quarantine').sum()}"
        )

        problematic_records = validated_df[
            validated_df["duplicate_action"] != "accept"
        ]

        if not problematic_records.empty:
            print("\nDuplicate details:")

            print(
                problematic_records[
                    [
                        source_id_column,
                        "duplicate_status",
                        "duplicate_action",
                    ]
                ].to_string(index=False)
            )


if __name__ == "__main__":
    main()

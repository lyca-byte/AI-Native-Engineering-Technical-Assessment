
from pathlib import Path

from app.services.data_validation_service import DataValidationService
from app.services.quarantine_service import QuarantineService


def main():
    """Inspect quarantine processing for login and transaction datasets."""

    service = DataValidationService()

    quarantine_service = QuarantineService(
        quarantine_dir="data/quarantine"
    )

    data_dir = Path("data/raw")

    # Load and normalize customer master data.
    raw_customers = service.load_csv(
        data_dir / "customer_profiles.csv",
        "customer_profiles",
    )

    customers = service.normalize_dataset(
        "customer_profiles",
        raw_customers,
    )

    # Load and normalize device master data.
    raw_devices = service.load_csv(
        data_dir / "devices.csv",
        "devices",
    )

    devices = service.normalize_dataset(
        "devices",
        raw_devices,
    )

    datasets = {
        "login_events": "event_id",
        "transactions": "transaction_id",
    }

    for dataset_name, source_id_column in datasets.items():
        source_file = f"{dataset_name}.csv"

        raw_df = service.load_csv(
            data_dir / source_file,
            dataset_name,
        )

        # Preserve original records for quarantine evidence.
        original_df = raw_df.copy()

        normalized_df = service.normalize_dataset(
            dataset_name,
            raw_df,
        )

        # Validate customer and device references.
        validated_df = service.validate_references(
            dataset_name=dataset_name,
            dataframe=normalized_df,
            customer_profiles=customers,
            devices=devices,
        )

        # Build quarantine records using original source data.
        quarantine_records = (
            quarantine_service.create_quarantine_records(
                dataframe=validated_df,
                raw_dataframe=original_df,
                source_file=source_file,
                source_record_id_column=source_id_column,
            )
        )

        # Persist quarantine records.
        output_path = quarantine_service.save_quarantine(
            dataset_name=dataset_name,
            quarantine_records=quarantine_records,
        )

        print(f"\n[{dataset_name}]")
        print(f"Records read: {len(raw_df)}")
        print(f"Records quarantined: {len(quarantine_records)}")
        print(f"Output: {output_path}")

        if not quarantine_records.empty:
            print("\nQuarantine details:")

            # display_columns = [
            #     column
            #     for column in [
            #         "source_record_id",
            #         "rejection_reasons",
            #         "source_file",
            #         "row_number",
            #     ]
            #     if column in quarantine_records.columns
            # ]
            display_columns = [
                column
                for column in [
                    "source_record_id",
                    "rejection_reasons",
                    "source_file",
                    "source_row_number",
                ]
                if column in quarantine_records.columns
            ]

            print(
                quarantine_records[display_columns].to_string(
                    index=False
                )
            )


if __name__ == "__main__":
    main()
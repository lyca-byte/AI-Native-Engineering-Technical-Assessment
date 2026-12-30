
from pathlib import Path

from app.services.data_validation_service import DataValidationService
from app.services.quarantine_service import QuarantineService


def main():
    """Run integrated validation, duplicate detection, and quarantine."""

    service = DataValidationService()

    quarantine_service = QuarantineService(
        quarantine_dir="data/quarantine"
    )

    data_dir = Path("data/raw")

    source_id_columns = {
        "customer_profiles": "customer_id",
        "devices": "device_id",
        "login_events": "event_id",
        "transactions": "transaction_id",
        "reviewed_outcomes": "review_id",
    }

    # Load and normalize master datasets first.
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

    total_quarantined = 0
    total_skipped = 0

    for dataset_name, source_id_column in source_id_columns.items():
        source_file = f"{dataset_name}.csv"

        # Preserve original raw data.
        raw_df = service.load_csv(
            data_dir / source_file,
            dataset_name,
        )

        # Normalize identifiers and timestamps.
        normalized_df = service.normalize_dataset(
            dataset_name,
            raw_df,
        )

        # Validate individual fields.
        validated_df = service.validate_record_fields(
            dataset_name=dataset_name,
            dataframe=normalized_df,
        )

        # Validate customer and device references.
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

        # Detect duplicate records.
        validated_df = service.validate_duplicates(
            dataset_name=dataset_name,
            dataframe=validated_df,
            source_id_column=source_id_column,
        )

        # Combine all rejection reasons.
        all_rejection_reasons = []

        for _, row in validated_df.iterrows():
            reasons = []

            reasons.extend(row["validation_issues"])
            reasons.extend(row["reference_issues"])

            # Identical duplicates are skipped, not quarantined.
            duplicate_status = row["duplicate_status"]

            if duplicate_status in {
                "missing_source_id",
                "conflicting_duplicate",
            }:
                reasons.extend(row["duplicate_issues"])

            all_rejection_reasons.append(
                list(dict.fromkeys(reasons))
            )

        validated_df["all_rejection_reasons"] = (
            all_rejection_reasons
        )

        # Create quarantine records using original raw data.
        quarantine_records = (
            quarantine_service.create_quarantine_records(
                dataframe=validated_df.assign(
                    reference_issues=all_rejection_reasons
                ),
                raw_dataframe=raw_df,
                source_file=source_file,
                source_record_id_column=source_id_column,
                rejection_reasons_column="reference_issues",
            )
        )

        output_path = quarantine_service.save_quarantine(
            dataset_name=dataset_name,
            quarantine_records=quarantine_records,
        )

        skipped_count = (
            validated_df["duplicate_action"] == "skip"
        ).sum()

        total_quarantined += len(quarantine_records)
        total_skipped += skipped_count

        print(f"\n[{dataset_name}]")
        print(f"Total records: {len(validated_df)}")
        print(f"Quarantined records: {len(quarantine_records)}")
        print(f"Identical duplicates skipped: {skipped_count}")
        print(f"Output: {output_path}")

        if not quarantine_records.empty:
            print("\nQuarantine details:")

            print(
                quarantine_records[
                    [
                        "source_row_number",
                        "source_record_id",
                        "rejection_reasons",
                    ]
                ].to_string(index=False)
            )

    print("\n" + "=" * 55)
    print("INTEGRATED QUARANTINE SUMMARY")
    print("=" * 55)
    print(f"Total quarantined records: {total_quarantined}")
    print(f"Total identical duplicates skipped: {total_skipped}")


if __name__ == "__main__":
    main()

from pathlib import Path

from app.services.data_validation_service import DataValidationService
from app.services.quarantine_service import QuarantineService

service = DataValidationService()

quarantine_service = QuarantineService(
    quarantine_dir="data/quarantine"
)

data_dir = Path("data/raw")

customers = service.load_csv(
    data_dir / "customer_profiles.csv",
    "customer_profiles",
)
customers = service.normalize_dataset(
    "customer_profiles",
    customers,
)

devices = service.load_csv(
    data_dir / "devices.csv",
    "devices",
)
devices = service.normalize_dataset(
    "devices",
    devices,
)

datasets = {
    "login_events": "event_id",
    "transactions": "transaction_id",
}

for dataset_name, source_id_column in datasets.items():
    source_file = f"{dataset_name}.csv"

    df = service.load_csv(
        data_dir / source_file,
        dataset_name,
    )

    # Simpan data asli sebelum proses normalisasi.
    raw_df = df.copy()

    normalized_df = service.normalize_dataset(
        dataset_name,
        df,
    )

    validated_df = service.validate_references(
        dataset_name=dataset_name,
        dataframe=normalized_df,
        customer_profiles=customers,
        devices=devices,
    )

    quarantine_records = (
        quarantine_service.create_quarantine_records(
            dataframe=validated_df,
            raw_dataframe=raw_df,
            source_file=source_file,
            source_record_id_column=source_id_column,
        )
    )

    output_path = quarantine_service.save_quarantine(
        dataset_name=dataset_name,
        quarantine_records=quarantine_records,
    )

    print(f"\n[{dataset_name}]")
    print(f"Quarantined records: {len(quarantine_records)}")
    print(f"Output: {output_path}")

    if not quarantine_records.empty:
        print(
            quarantine_records[
                [
                    "source_row_number",
                    "source_record_id",
                    "rejection_reasons",
                ]
            ].to_string(index=False)
        )
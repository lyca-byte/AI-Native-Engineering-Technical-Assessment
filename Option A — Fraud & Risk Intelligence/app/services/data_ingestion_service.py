
import csv
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd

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


DATASET_CONFIG = {
    "customer_profiles": {
        "filename": "customer_profiles_cleaned.csv",
        "model": CustomerProfile,
    },
    "devices": {
        "filename": "devices_cleaned.csv",
        "model": Device,
    },
    "login_events": {
        "filename": "login_events_cleaned.csv",
        "model": LoginEvent,
    },
    "transactions": {
        "filename": "transactions_cleaned.csv",
        "model": Transaction,
    },
    "reviewed_outcomes": {
        "filename": "reviewed_outcomes_cleaned.csv",
        "model": ReviewedOutcome,
    },
}


TIMESTAMP_COLUMNS = {
    "registration_date",
    "first_seen_at",
    "event_timestamp",
    "transaction_timestamp",
    "review_timestamp",
}

DECIMAL_COLUMNS = {"amount"}
BOOLEAN_COLUMNS = {"legacy_blocked"}


QUARANTINE_COLUMNS = [
    "source_file",
    "source_row_number",
    "source_record_id",
    "rejection_reasons",
    "quarantined_at",
    "raw_record",
]


def utc_now():
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def convert_value(column_name, value):
    """Convert CSV values into Python types expected by ORM models."""

    if pd.isna(value):
        return None

    if column_name in TIMESTAMP_COLUMNS:
        return pd.to_datetime(
            value,
            utc=True,
            errors="raise",
        ).to_pydatetime()

    if column_name in DECIMAL_COLUMNS:
        return Decimal(str(value))

    if column_name in BOOLEAN_COLUMNS:
        normalized_value = str(value).strip().lower()

        if normalized_value == "true":
            return True

        if normalized_value == "false":
            return False

        raise ValueError(
            f"Invalid boolean value for {column_name}: {value}"
        )

    return str(value)


def normalize_datetime_for_comparison(value):
    """Normalize datetime values to UTC-naive datetimes."""

    if value is None:
        return None

    if value.tzinfo is None:
        return value

    return value.astimezone(timezone.utc).replace(tzinfo=None)


def values_are_equal(existing_value, incoming_value):
    """Compare existing database values with incoming CSV values."""

    if isinstance(existing_value, datetime) and isinstance(
        incoming_value, datetime
    ):
        return (
            normalize_datetime_for_comparison(existing_value)
            == normalize_datetime_for_comparison(incoming_value)
        )

    if isinstance(existing_value, Decimal):
        return existing_value == Decimal(str(incoming_value))

    return existing_value == incoming_value


def record_matches(existing_object, incoming_record, model):
    """Check whether all mapped column values are identical."""

    for column in model.__table__.columns:
        column_name = column.name

        existing_value = getattr(existing_object, column_name)
        incoming_value = incoming_record.get(column_name)

        if not values_are_equal(
            existing_value,
            incoming_value,
        ):
            return False

    return True


def save_ingestion_conflicts(dataset_name, conflict_records):
    """Append conflicting records to the ingestion quarantine CSV."""

    if not conflict_records:
        return None

    quarantine_dir = Path(settings.QUARANTINE_DATA_DIR)
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    quarantine_path = (
        quarantine_dir
        / f"ingestion_conflicts_{dataset_name}.csv"
    )

    file_exists = quarantine_path.exists()

    with quarantine_path.open(
        mode="a",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=QUARANTINE_COLUMNS,
        )

        if not file_exists:
            writer.writeheader()

        writer.writerows(conflict_records)

    return quarantine_path


def create_ingestion_batch(db, dataset_name):
    """Create and persist a new running ingestion batch."""

    batch = IngestionBatch(
        dataset_name=dataset_name,
        started_at=utc_now(),
        records_read=0,
        records_accepted=0,
        records_rejected=0,
        records_updated=0,
        duplicates_skipped=0,
        status="running",
    )

    db.add(batch)
    db.commit()
    db.refresh(batch)

    return batch


def update_batch_summary(
    db,
    batch,
    results,
    status,
):
    """Update ingestion batch statistics and completion time."""

    batch.records_read = results["records_read"]
    batch.records_accepted = results["records_inserted"]
    batch.records_rejected = results["conflicts_quarantined"]
    batch.records_updated = 0
    batch.duplicates_skipped = results["duplicates_skipped"]
    batch.completed_at = utc_now()
    batch.status = status

    db.commit()


def ingest_dataset(dataset_name):
    """
    Ingest one cleaned CSV dataset with idempotency
    and persistent batch tracking.
    """

    if dataset_name not in DATASET_CONFIG:
        raise ValueError(
            f"Unsupported dataset: {dataset_name}"
        )

    dataset_config = DATASET_CONFIG[dataset_name]

    csv_path = (
        Path(settings.PROCESSED_DATA_DIR)
        / dataset_config["filename"]
    )

    db = SessionLocal()

    batch = None

    results = {
        "records_read": 0,
        "records_inserted": 0,
        "duplicates_skipped": 0,
        "conflicts_quarantined": 0,
    }

    conflict_records = []

    try:
        # Create a persistent batch before processing.
        batch = create_ingestion_batch(
            db,
            dataset_name,
        )

        if not csv_path.exists():
            raise FileNotFoundError(
                f"Cleaned dataset not found: {csv_path}"
            )

        dataframe = pd.read_csv(
            csv_path,
            keep_default_na=True,
        )

        results["records_read"] = len(dataframe)

        model = dataset_config["model"]

        primary_key_columns = list(
            model.__table__.primary_key.columns
        )

        if len(primary_key_columns) != 1:
            raise ValueError(
                f"Expected one primary key for {dataset_name}"
            )

        primary_key_name = primary_key_columns[0].name

        for dataframe_index, raw_record in dataframe.iterrows():
            incoming_record = {
                column_name: convert_value(column_name, value)
                for column_name, value in raw_record.items()
            }

            record_id = incoming_record.get(primary_key_name)

            if record_id is None:
                raise ValueError(
                    f"Missing primary key in {dataset_name}, "
                    f"CSV row {dataframe_index + 2}"
                )

            existing_object = db.get(
                model,
                record_id,
            )

            if existing_object is None:
                new_object = model(**incoming_record)

                db.add(new_object)
                db.flush()

                results["records_inserted"] += 1
                continue

            if record_matches(
                existing_object,
                incoming_record,
                model,
            ):
                results["duplicates_skipped"] += 1
                continue

            conflict_records.append({
                "source_file": dataset_config["filename"],
                "source_row_number": dataframe_index + 2,
                "source_record_id": record_id,
                "rejection_reasons": json.dumps([
                    "conflicting_existing_record"
                ]),
                "quarantined_at": utc_now().isoformat(),
                "raw_record": json.dumps(
                    raw_record.to_dict(),
                    default=str,
                ),
            })

            results["conflicts_quarantined"] += 1

        # Persist conflicts before completing the batch.
        save_ingestion_conflicts(
            dataset_name,
            conflict_records,
        )

        # Commit data and update batch summary.
        update_batch_summary(
            db,
            batch,
            results,
            status="completed",
        )

        return {
            "batch_id": batch.id,
            **results,
            "status": batch.status,
        }

    except Exception:
        db.rollback()

        if batch is not None:
            try:
                failed_batch = db.get(
                    IngestionBatch,
                    batch.id,
                )

                if failed_batch is not None:
                    failed_results = {
                        "records_read": results["records_read"],
                        "records_inserted": 0,
                        "duplicates_skipped": 0,
                        "conflicts_quarantined": 0,
                    }

                    update_batch_summary(
                        db,
                        failed_batch,
                        failed_results,
                        status="failed",
                    )

            except Exception:
                db.rollback()

        raise

    finally:
        db.close()


def ingest_all_datasets():
    """Ingest all datasets in foreign-key dependency order."""

    ingestion_order = [
        "customer_profiles",
        "devices",
        "login_events",
        "transactions",
        "reviewed_outcomes",
    ]

    results = {}

    for dataset_name in ingestion_order:
        results[dataset_name] = ingest_dataset(
            dataset_name
        )

    return results

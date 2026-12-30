
import csv
import json

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ingestion_batch import IngestionBatch
from app.schemas.data_quality import (
    DataQualityResponse,
    DataQualityTotalsSchema,
    DatasetQualitySchema,
    QuarantineRecordSchema,
)


class DataQualityAPIService:
    """Read-only service for generating data quality reports."""

    DATASET_FILES = {
        "customer_profiles": {
            "raw": "customer_profiles.csv",
            "processed": "customer_profiles_cleaned.csv",
        },
        "devices": {
            "raw": "devices.csv",
            "processed": "devices_cleaned.csv",
        },
        "login_events": {
            "raw": "login_events.csv",
            "processed": "login_events_cleaned.csv",
        },
        "transactions": {
            "raw": "transactions.csv",
            "processed": "transactions_cleaned.csv",
        },
        "reviewed_outcomes": {
            "raw": "reviewed_outcomes.csv",
            "processed": "reviewed_outcomes_cleaned.csv",
        },
    }

    @staticmethod
    def normalize_datetime(value: datetime | None) -> datetime | None:
        """Normalize a datetime value to UTC."""

        if value is None:
            return None

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def parse_datetime(cls, value: Any) -> datetime | None:
        """Parse a datetime value and normalize it to UTC."""

        if value is None or value == "":
            return None

        if isinstance(value, datetime):
            return cls.normalize_datetime(value)

        try:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            )
        except ValueError:
            return None

        return cls.normalize_datetime(parsed)

    @staticmethod
    def parse_json_value(value: Any) -> Any:
        """Parse a JSON string while preserving non-JSON values."""

        if value is None or value == "":
            return None

        if not isinstance(value, str):
            return value

        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value

    @staticmethod
    def count_csv_records(file_path: Path) -> int:
        """Count data records in a CSV file, excluding its header."""

        if not file_path.exists():
            raise FileNotFoundError(
                f"Required dataset file not found: {file_path}"
            )

        with file_path.open(
            mode="r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            return sum(1 for _ in csv.DictReader(file))

    @classmethod
    def load_dataset_file_counts(cls) -> dict[str, dict[str, int]]:
        """Load raw and processed record counts for every dataset."""

        counts = {}

        for dataset_name, filenames in cls.DATASET_FILES.items():
            raw_path = (
                Path(settings.RAW_DATA_DIR)
                / filenames["raw"]
            )

            processed_path = (
                Path(settings.PROCESSED_DATA_DIR)
                / filenames["processed"]
            )

            raw_count = cls.count_csv_records(raw_path)
            processed_count = cls.count_csv_records(processed_path)

            if processed_count > raw_count:
                raise ValueError(
                    f"Processed record count exceeds raw count "
                    f"for dataset '{dataset_name}'."
                )

            counts[dataset_name] = {
                "records_read": raw_count,
                "records_accepted": processed_count,
            }

        return counts

    @staticmethod
    def load_latest_ingestion_batches(
        db: Session,
    ) -> dict[str, IngestionBatch]:
        """Load the latest ingestion batch for each dataset."""

        statement = (
            select(IngestionBatch)
            .order_by(
                IngestionBatch.dataset_name.asc(),
                IngestionBatch.completed_at.desc(),
                IngestionBatch.id.desc(),
            )
        )

        batches = db.execute(statement).scalars().all()

        latest_batches = {}

        for batch in batches:
            if batch.dataset_name not in latest_batches:
                latest_batches[batch.dataset_name] = batch

        return latest_batches

    @staticmethod
    def discover_quarantine_files() -> list[Path]:
        """Find quarantine CSV files."""

        quarantine_dir = Path(settings.QUARANTINE_DATA_DIR)

        if not quarantine_dir.exists():
            return []

        return sorted(quarantine_dir.glob("*.csv"))

    @classmethod
    def load_quarantine_records(
        cls,
        sample_limit: int = 10,
    ) -> tuple[int, list[QuarantineRecordSchema], dict[str, int]]:
        """
        Load unique quarantined records.

        Duplicate quarantine entries are identified using:
        (source_file, source_row_number).

        Returns:
            Total unique records,
            sample records,
            unique quarantine counts grouped by dataset.
        """

        if sample_limit < 0:
            raise ValueError(
                "sample_limit must be greater than or equal to zero."
            )

        quarantine_files = cls.discover_quarantine_files()

        unique_records = {}
        dataset_counts = {}

        for file_path in quarantine_files:
            with file_path.open(
                mode="r",
                encoding="utf-8-sig",
                newline="",
            ) as file:
                reader = csv.DictReader(file)

                for line_number, row in enumerate(reader, start=2):
                    source_file = (
                        row.get("source_file") or file_path.name
                    ).strip()

                    source_row_value = row.get(
                        "source_row_number"
                    ) or row.get("row_number")

                    source_row_number = None

                    if source_row_value not in (None, ""):
                        try:
                            source_row_number = int(
                                source_row_value
                            )
                        except (TypeError, ValueError):
                            raise ValueError(
                                f"Invalid source row number in "
                                f"{file_path.name}, line {line_number}."
                            )

                    source_record_id = (
                        row.get("source_record_id") or None
                    )

                    if source_record_id is not None:
                        source_record_id = source_record_id.strip()

                    if source_row_number is not None:
                        unique_key = (
                            source_file,
                            source_row_number,
                        )
                    elif source_record_id:
                        unique_key = (
                            source_file,
                            source_record_id,
                        )
                    else:
                        unique_key = (
                            source_file,
                            file_path.name,
                            line_number,
                        )

                    if unique_key in unique_records:
                        continue

                    dataset_name = Path(source_file).stem.lower()

                    if dataset_name not in cls.DATASET_FILES:
                        raise ValueError(
                            f"Unknown quarantine source file: "
                            f"{source_file}"
                        )

                    rejection_reasons = cls.parse_json_value(
                        row.get("rejection_reasons")
                    )

                    if rejection_reasons is None:
                        rejection_reasons = []
                    elif isinstance(rejection_reasons, str):
                        rejection_reasons = [rejection_reasons]
                    elif not isinstance(rejection_reasons, list):
                        raise ValueError(
                            f"Invalid rejection_reasons in "
                            f"{file_path.name}, line {line_number}."
                        )

                    raw_record = cls.parse_json_value(
                        row.get("raw_record")
                    )

                    if raw_record is not None and not isinstance(
                        raw_record, dict
                    ):
                        raise ValueError(
                            f"Invalid raw_record in "
                            f"{file_path.name}, line {line_number}."
                        )

                    quarantined_at = cls.parse_datetime(
                        row.get("quarantined_at")
                    )

                    if quarantined_at is None:
                        raise ValueError(
                            f"Invalid quarantined_at in "
                            f"{file_path.name}, line {line_number}."
                        )

                    record = QuarantineRecordSchema(
                        source_file=source_file,
                        source_row_number=source_row_number,
                        source_record_id=source_record_id,
                        rejection_reasons=rejection_reasons,
                        quarantined_at=quarantined_at,
                        raw_record=raw_record,
                    )

                    unique_records[unique_key] = record

                    dataset_counts[dataset_name] = (
                        dataset_counts.get(dataset_name, 0) + 1
                    )

        records = list(unique_records.values())

        return (
            len(records),
            records[:sample_limit],
            dataset_counts,
        )

    @classmethod
    def build_dataset_summaries(
        cls,
        file_counts: dict[str, dict[str, int]],
        quarantine_counts: dict[str, int],
        latest_batches: dict[str, IngestionBatch],
    ) -> list[DatasetQualitySchema]:
        """Build quality summaries for all configured datasets."""

        summaries = []

        for dataset_name, counts in file_counts.items():
            records_read = counts["records_read"]
            records_accepted = counts["records_accepted"]

            records_rejected = quarantine_counts.get(
                dataset_name,
                0,
            )

            source_duplicates_skipped = (
                records_read
                - records_accepted
                - records_rejected
            )

            if source_duplicates_skipped < 0:
                raise ValueError(
                    f"Data quality counts are inconsistent for "
                    f"dataset '{dataset_name}'. "
                    f"Raw={records_read}, "
                    f"processed={records_accepted}, "
                    f"quarantined={records_rejected}."
                )

            batch = latest_batches.get(dataset_name)

            records_updated = (
                batch.records_updated if batch else 0
            )

            duplicates_skipped = (
                batch.duplicates_skipped if batch else 0
            )

            status = batch.status if batch else "not_processed"

            last_processed_at = (
                cls.normalize_datetime(batch.completed_at)
                if batch
                else None
            )

            summaries.append(
                DatasetQualitySchema(
                    dataset_name=dataset_name,
                    records_read=records_read,
                    records_accepted=records_accepted,
                    records_rejected=records_rejected,
                    source_duplicates_skipped=(
                        source_duplicates_skipped
                    ),
                    records_updated=records_updated,
                    duplicates_skipped=duplicates_skipped,
                    status=status,
                    last_processed_at=last_processed_at,
                )
            )

        return summaries

    @classmethod
    def generate_report(
        cls,
        db: Session,
        quarantine_sample_limit: int = 10,
    ) -> DataQualityResponse:
        """Generate an aggregated read-only data quality report."""

        file_counts = cls.load_dataset_file_counts()

        latest_batches = cls.load_latest_ingestion_batches(db)

        (
            quarantine_records_total,
            quarantine_sample,
            quarantine_counts,
        ) = cls.load_quarantine_records(
            sample_limit=quarantine_sample_limit
        )

        datasets = cls.build_dataset_summaries(
            file_counts=file_counts,
            quarantine_counts=quarantine_counts,
            latest_batches=latest_batches,
        )

        totals = DataQualityTotalsSchema(
            records_read=sum(
                item.records_read for item in datasets
            ),
            records_accepted=sum(
                item.records_accepted for item in datasets
            ),
            records_rejected=sum(
                item.records_rejected for item in datasets
            ),
            source_duplicates_skipped=sum(
                item.source_duplicates_skipped
                for item in datasets
            ),
            records_updated=sum(
                item.records_updated for item in datasets
            ),
            duplicates_skipped=sum(
                item.duplicates_skipped for item in datasets
            ),
        )

        if totals.records_rejected != quarantine_records_total:
            raise ValueError(
                "Data quality totals do not match the unique "
                "quarantine record count."
            )

        return DataQualityResponse(
            generated_at=datetime.now(timezone.utc),
            totals=totals,
            datasets=datasets,
            quarantine_records_total=quarantine_records_total,
            quarantine_sample=quarantine_sample,
        )


from datetime import datetime
from typing import Any

from pydantic import BaseModel


class DatasetQualitySchema(BaseModel):
    """Data quality summary for one dataset."""

    dataset_name: str

    records_read: int
    records_accepted: int
    records_rejected: int
    source_duplicates_skipped: int

    records_updated: int
    duplicates_skipped: int

    status: str
    last_processed_at: datetime | None = None


class QuarantineRecordSchema(BaseModel):
    """Information about one rejected record."""

    source_file: str
    source_row_number: int | None = None
    source_record_id: str | None = None

    rejection_reasons: list[str]

    quarantined_at: datetime
    raw_record: dict[str, Any] | None = None


class DataQualityTotalsSchema(BaseModel):
    """Aggregated data quality counts across datasets."""

    records_read: int
    records_accepted: int
    records_rejected: int
    source_duplicates_skipped: int

    records_updated: int
    duplicates_skipped: int


class DataQualityResponse(BaseModel):
    """Overall data quality report."""

    generated_at: datetime

    totals: DataQualityTotalsSchema
    datasets: list[DatasetQualitySchema]

    quarantine_records_total: int
    quarantine_sample: list[QuarantineRecordSchema]

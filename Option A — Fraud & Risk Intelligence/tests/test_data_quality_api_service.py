
import csv
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.data_quality_api_service import DataQualityAPIService
from app.core.config import settings
from app.database.base import Base
from app.models.ingestion_batch import IngestionBatch


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def write_csv(file_path, rows):
    """Write test records to a CSV file."""

    file_path.parent.mkdir(parents=True, exist_ok=True)

    if rows:
        fieldnames = list(rows[0].keys())
    else:
        fieldnames = ["id"]

    with file_path.open(
        mode="w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def data_directories(tmp_path, monkeypatch):
    """Create isolated raw, processed, and quarantine directories."""

    raw_dir = tmp_path / "raw"
    processed_dir = tmp_path / "processed"
    quarantine_dir = tmp_path / "quarantine"

    raw_dir.mkdir()
    processed_dir.mkdir()
    quarantine_dir.mkdir()

    monkeypatch.setattr(settings, "RAW_DATA_DIR", raw_dir)
    monkeypatch.setattr(
        settings,
        "PROCESSED_DATA_DIR",
        processed_dir,
    )
    monkeypatch.setattr(
        settings,
        "QUARANTINE_DATA_DIR",
        quarantine_dir,
    )

    return {
        "raw": raw_dir,
        "processed": processed_dir,
        "quarantine": quarantine_dir,
    }


@pytest.fixture
def complete_dataset_files(data_directories):
    """Create all five required raw and processed CSV datasets."""

    record_counts = {
        "customer_profiles": (3, 2),
        "devices": (2, 2),
        "login_events": (4, 2),
        "transactions": (5, 4),
        "reviewed_outcomes": (1, 1),
    }

    for dataset_name, (
        raw_count,
        processed_count,
    ) in record_counts.items():

        raw_rows = [
            {"id": f"RAW{i + 1}"}
            for i in range(raw_count)
        ]

        processed_rows = [
            {"id": f"PROCESSED{i + 1}"}
            for i in range(processed_count)
        ]

        write_csv(
            data_directories["raw"]
            / f"{dataset_name}.csv",
            raw_rows,
        )

        write_csv(
            data_directories["processed"]
            / f"{dataset_name}_cleaned.csv",
            processed_rows,
        )

    return data_directories


def make_quarantine_record(
    source_file="login_events.csv",
    source_row_number=10,
):
    """Create a valid quarantine record for testing."""

    return {
        "source_file": source_file,
        "source_row_number": str(source_row_number),
        "source_record_id": f"RECORD{source_row_number}",
        "rejection_reasons": '["unknown_customer_id"]',
        "quarantined_at": "2026-10-31T17:00:00+00:00",
        "raw_record": '{"customer_id": "UNKNOWN001"}',
    }


def test_generate_report_aggregates_data_correctly(
    db_session,
    complete_dataset_files,
):
    """Report should aggregate dataset counts and latest batches."""

    quarantine_file = (
        complete_dataset_files["quarantine"]
        / "login_events_quarantine.csv"
    )

    first_record = make_quarantine_record()

    # The same source record is intentionally written twice.
    write_csv(
        quarantine_file,
        [
            first_record,
            first_record,
        ],
    )

    old_batch = IngestionBatch(
        dataset_name="login_events",
        started_at=datetime(
            2026, 10, 30, 10, 0, tzinfo=timezone.utc
        ),
        completed_at=datetime(
            2026, 10, 30, 10, 5, tzinfo=timezone.utc
        ),
        records_read=4,
        records_accepted=2,
        records_rejected=1,
        records_updated=1,
        duplicates_skipped=1,
        status="completed",
    )

    latest_batch = IngestionBatch(
        dataset_name="login_events",
        started_at=datetime(
            2026, 10, 31, 10, 0, tzinfo=timezone.utc
        ),
        completed_at=datetime(
            2026, 10, 31, 10, 5, tzinfo=timezone.utc
        ),
        records_read=4,
        records_accepted=2,
        records_rejected=1,
        records_updated=3,
        duplicates_skipped=2,
        status="completed",
    )

    db_session.add_all([old_batch, latest_batch])
    db_session.commit()

    result = DataQualityAPIService.generate_report(
        db=db_session,
    )

    assert len(result.datasets) == 5

    # Aggregate raw and processed CSV counts.
    assert result.totals.records_read == 15
    assert result.totals.records_accepted == 11

    # Duplicate quarantine entries must count only once.
    assert result.totals.records_rejected == 1
    assert result.quarantine_records_total == 1

    # Raw - accepted - rejected = source duplicates.
    assert result.totals.source_duplicates_skipped == 3

    # Values must come from the latest ingestion batch.
    assert result.totals.records_updated == 3
    assert result.totals.duplicates_skipped == 2

    login_summary = next(
        item
        for item in result.datasets
        if item.dataset_name == "login_events"
    )

    assert login_summary.records_read == 4
    assert login_summary.records_accepted == 2
    assert login_summary.records_rejected == 1
    assert login_summary.source_duplicates_skipped == 1

    assert login_summary.records_updated == 3
    assert login_summary.duplicates_skipped == 2
    assert login_summary.status == "completed"

    assert len(result.quarantine_sample) == 1

    quarantine_record = result.quarantine_sample[0]

    assert quarantine_record.source_file == "login_events.csv"
    assert quarantine_record.source_row_number == 10
    assert quarantine_record.rejection_reasons == [
        "unknown_customer_id"
    ]
    assert quarantine_record.raw_record == {
        "customer_id": "UNKNOWN001"
    }


def test_generate_report_with_zero_quarantine_sample_limit(
    db_session,
    complete_dataset_files,
):
    """Zero sample limit should hide samples but preserve total counts."""

    quarantine_file = (
        complete_dataset_files["quarantine"]
        / "login_events_quarantine.csv"
    )

    write_csv(
        quarantine_file,
        [make_quarantine_record()],
    )

    result = DataQualityAPIService.generate_report(
        db=db_session,
        quarantine_sample_limit=0,
    )

    assert result.quarantine_records_total == 1
    assert result.quarantine_sample == []
    assert result.totals.records_rejected == 1


def test_generate_report_rejects_negative_sample_limit(
    db_session,
):
    """Negative quarantine sample limits should raise ValueError."""

    with pytest.raises(
        ValueError,
        match="sample_limit must be greater than or equal to zero",
    ):
        DataQualityAPIService.generate_report(
            db=db_session,
            quarantine_sample_limit=-1,
        )


def test_generate_report_missing_required_dataset_file(
    db_session,
    data_directories,
):
    """Missing required CSV files should raise FileNotFoundError."""

    with pytest.raises(
        FileNotFoundError,
        match="Required dataset file not found",
    ):
        DataQualityAPIService.generate_report(
            db=db_session,
        )


def test_generate_report_processed_count_exceeds_raw_count(
    db_session,
    complete_dataset_files,
):
    """Processed records must not exceed raw records."""

    write_csv(
        complete_dataset_files["processed"]
        / "customer_profiles_cleaned.csv",
        [
            {"id": "P1"},
            {"id": "P2"},
            {"id": "P3"},
            {"id": "P4"},
        ],
    )

    with pytest.raises(
        ValueError,
        match="Processed record count exceeds raw count",
    ):
        DataQualityAPIService.generate_report(
            db=db_session,
        )


def test_generate_report_rejects_inconsistent_quarantine_counts(
    db_session,
    complete_dataset_files,
):
    """Quarantined records cannot exceed available raw records."""

    write_csv(
        complete_dataset_files["raw"]
        / "login_events.csv",
        [{"id": "RAW1"}],
    )

    write_csv(
        complete_dataset_files["processed"]
        / "login_events_cleaned.csv",
        [],
    )

    write_csv(
        complete_dataset_files["quarantine"]
        / "login_events_quarantine.csv",
        [
            make_quarantine_record(
                source_row_number=10
            ),
            make_quarantine_record(
                source_row_number=11
            ),
        ],
    )

    with pytest.raises(
        ValueError,
        match="Data quality counts are inconsistent",
    ):
        DataQualityAPIService.generate_report(
            db=db_session,
        )


def test_generate_report_rejects_unknown_quarantine_source(
    db_session,
    complete_dataset_files,
):
    """Unknown quarantine source files must not be accepted."""

    write_csv(
        complete_dataset_files["quarantine"]
        / "unknown_quarantine.csv",
        [
            make_quarantine_record(
                source_file="unknown_dataset.csv"
            )
        ],
    )

    with pytest.raises(
        ValueError,
        match="Unknown quarantine source file",
    ):
        DataQualityAPIService.generate_report(
            db=db_session,
        )


def test_generate_report_rejects_invalid_quarantine_timestamp(
    db_session,
    complete_dataset_files,
):
    """Quarantine records require a valid timestamp."""

    record = make_quarantine_record()
    record["quarantined_at"] = "invalid-timestamp"

    write_csv(
        complete_dataset_files["quarantine"]
        / "login_events_quarantine.csv",
        [record],
    )

    with pytest.raises(
        ValueError,
        match="Invalid quarantined_at",
    ):
        DataQualityAPIService.generate_report(
            db=db_session,
        )


def test_generate_report_does_not_modify_source_data_or_database(
    db_session,
    complete_dataset_files,
):
    """Generating a report must not mutate CSV files or DB records."""

    quarantine_file = (
        complete_dataset_files["quarantine"]
        / "login_events_quarantine.csv"
    )

    write_csv(
        quarantine_file,
        [make_quarantine_record()],
    )

    source_files = [
        *complete_dataset_files["raw"].glob("*.csv"),
        *complete_dataset_files["processed"].glob("*.csv"),
        *complete_dataset_files["quarantine"].glob("*.csv"),
    ]

    original_contents = {
        path: path.read_bytes()
        for path in source_files
    }

    batch = IngestionBatch(
        dataset_name="login_events",
        started_at=datetime(
            2026, 10, 31, 10, 0, tzinfo=timezone.utc
        ),
        completed_at=datetime(
            2026, 10, 31, 10, 5, tzinfo=timezone.utc
        ),
        records_read=4,
        records_accepted=2,
        records_rejected=1,
        records_updated=0,
        duplicates_skipped=0,
        status="completed",
    )

    db_session.add(batch)
    db_session.commit()

    original_batch_count = len(
        db_session.execute(
            select(IngestionBatch)
        ).scalars().all()
    )

    DataQualityAPIService.generate_report(
        db=db_session,
    )

    # Source files must remain unchanged.
    for path, original_content in original_contents.items():
        assert path.read_bytes() == original_content

    # Database records must remain unchanged.
    current_batch_count = len(
        db_session.execute(
            select(IngestionBatch)
        ).scalars().all()
    )

    assert current_batch_count == original_batch_count

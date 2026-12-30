
import json

import pandas as pd
import pytest

from app.services.data_validation_service import (
    DataValidationService,
    DatasetStructureError,
)
from app.services.quarantine_service import QuarantineService
from app.services.data_cleaning_service import DataCleaningService


@pytest.fixture
def validation_service():
    """Provides a DataValidationService instance."""
    return DataValidationService()


def make_login_events():
    """Creates a small login dataset for validation tests."""
    return pd.DataFrame([
        {
            "event_id": "LOGIN001",
            "customer_id": "CUST001",
            "device_id": "DEV001",
            "event_timestamp": "2026-09-10T10:00:00+07:00",
            "ip_address": "192.0.2.10",
            "location": "Bandung",
            "login_status": "Success",
        }
    ])


def make_customer_profiles():
    """Creates a normalized customer master dataset."""
    raw = pd.DataFrame([
        {
            "customer_id": "CUST001",
            "full_name": "Test Customer",
            "email": "test@example.com",
            "phone_number": "081234567890",
            "registration_date": "2026-08-01T10:00:00+07:00",
            "account_status": "Active",
            "legacy_blocked": "false",
        }
    ])

    return DataValidationService().normalize_dataset(
        "customer_profiles",
        raw,
    )


def make_devices():
    """Creates a normalized device master dataset."""
    raw = pd.DataFrame([
        {
            "device_id": "DEV001",
            "device_type": "Smartphone",
            "operating_system": "Android",
            "browser": "Chrome",
            "first_seen_at": "2026-09-01T10:00:00+07:00",
        }
    ])

    return DataValidationService().normalize_dataset(
        "devices",
        raw,
    )


# ============================================================
# DATA VALIDATION SERVICE
# ============================================================

def test_validate_dataset_structure_detects_missing_columns(
    validation_service,
):
    dataframe = pd.DataFrame({
        "customer_id": ["CUST001"],
        "full_name": ["Test Customer"],
    })

    missing = validation_service.validate_dataset_structure(
        "customer_profiles",
        dataframe,
    )

    assert "email" in missing
    assert "registration_date" in missing
    assert "legacy_blocked" in missing


def test_load_csv_rejects_missing_required_columns(
    validation_service,
    tmp_path,
):
    csv_path = tmp_path / "invalid_customers.csv"

    pd.DataFrame({
        "customer_id": ["CUST001"],
        "full_name": ["Test Customer"],
    }).to_csv(csv_path, index=False)

    with pytest.raises(DatasetStructureError) as exc_info:
        validation_service.load_csv(
            csv_path,
            "customer_profiles",
        )

    assert exc_info.value.dataset_name == "customer_profiles"
    assert "email" in exc_info.value.missing_columns


def test_normalize_identifier_and_mixed_timestamps(
    validation_service,
):
    identifiers = pd.Series([
        " cust001 ",
        "Dev001",
        "   ",
    ])

    normalized_ids = validation_service.normalize_identifier(
        identifiers
    )

    assert normalized_ids.iloc[0] == "CUST001"
    assert normalized_ids.iloc[1] == "DEV001"
    assert pd.isna(normalized_ids.iloc[2])

    timestamps = pd.Series([
        "2026-09-10T10:00:00+07:00",
        "2026-09-10T03:00:00Z",
        "invalid-timestamp",
    ])

    normalized_timestamps = (
        validation_service.normalize_timestamp(timestamps)
    )

    assert normalized_timestamps.iloc[0] == (
        normalized_timestamps.iloc[1]
    )
    assert str(normalized_timestamps.dtype) == "datetime64[ns, UTC]"
    assert pd.isna(normalized_timestamps.iloc[2])


def test_normalize_dataset_preserves_original_columns(
    validation_service,
):
    raw = make_login_events()

    normalized = validation_service.normalize_dataset(
        "login_events",
        raw,
    )

    assert normalized.loc[0, "customer_id"] == "CUST001"
    assert normalized.loc[0, "customer_id_normalized"] == "CUST001"
    assert "event_timestamp_utc" in normalized.columns

    assert "event_timestamp" in normalized.columns
    assert normalized.loc[0, "event_timestamp"] == (
        raw.loc[0, "event_timestamp"]
    )


def test_validate_record_fields_detects_invalid_login_fields(
    validation_service,
):
    raw = make_login_events()

    raw.loc[0, "login_status"] = "Unknown"
    raw.loc[0, "ip_address"] = "not-an-ip"
    raw.loc[0, "event_timestamp"] = "invalid-timestamp"

    normalized = validation_service.normalize_dataset(
        "login_events",
        raw,
    )

    validated = validation_service.validate_record_fields(
        "login_events",
        normalized,
    )

    issues = validated.loc[0, "validation_issues"]

    assert "invalid_category:login_status" in issues
    assert "invalid_ip_address" in issues
    assert "invalid_timestamp:event_timestamp" in issues
    assert validated.loc[0, "validation_valid"] == False


def test_validate_record_fields_detects_invalid_transaction_amount(
    validation_service,
):
    raw = pd.DataFrame([
        {
            "transaction_id": "TXN001",
            "customer_id": "CUST001",
            "device_id": "DEV001",
            "transaction_timestamp": "2026-09-10T10:00:00+07:00",
            "amount": "-50000",
            "transaction_type": "Transfer",
            "transaction_status": "Success",
            "merchant_id": "MER001",
        }
    ])

    normalized = validation_service.normalize_dataset(
        "transactions",
        raw,
    )

    validated = validation_service.validate_record_fields(
        "transactions",
        normalized,
    )

    assert (
        "non_positive_transaction_amount"
        in validated.loc[0, "validation_issues"]
    )


def test_validate_record_fields_checks_legacy_blocked_format_only(
    validation_service,
):
    raw = pd.DataFrame([
        {
            "customer_id": "CUST001",
            "full_name": "Test Customer",
            "email": "test@example.com",
            "phone_number": "081234567890",
            "registration_date": "2026-08-01T10:00:00+07:00",
            "account_status": "Active",
            "legacy_blocked": "invalid-value",
        }
    ])

    normalized = validation_service.normalize_dataset(
        "customer_profiles",
        raw,
    )

    validated = validation_service.validate_record_fields(
        "customer_profiles",
        normalized,
    )

    assert (
        "invalid_boolean:legacy_blocked"
        in validated.loc[0, "validation_issues"]
    )

    # The field is checked for format only.
    # It is not interpreted as a fraud label or risk outcome.
    assert not any(
        "fraud" in issue.lower()
        for issue in validated.loc[0, "validation_issues"]
    )


def test_validate_references_detects_unknown_customer_and_device(
    validation_service,
):
    raw = make_login_events()

    raw.loc[0, "customer_id"] = "UNKNOWN001"
    raw.loc[0, "device_id"] = "UNKNOWNDEV"

    normalized = validation_service.normalize_dataset(
        "login_events",
        raw,
    )

    validated = validation_service.validate_references(
        dataset_name="login_events",
        dataframe=normalized,
        customer_profiles=make_customer_profiles(),
        devices=make_devices(),
    )

    issues = validated.loc[0, "reference_issues"]

    assert "unknown_customer_reference" in issues
    assert "unknown_device_reference" in issues
    assert validated.loc[0, "reference_valid"] == False


def test_validate_references_detects_activity_before_device_first_seen(
    validation_service,
):
    raw = make_login_events()

    raw.loc[0, "event_timestamp"] = (
        "2026-08-31T10:00:00+07:00"
    )

    normalized = validation_service.normalize_dataset(
        "login_events",
        raw,
    )

    validated = validation_service.validate_references(
        dataset_name="login_events",
        dataframe=normalized,
        customer_profiles=make_customer_profiles(),
        devices=make_devices(),
    )

    assert (
        "activity_before_device_first_seen"
        in validated.loc[0, "reference_issues"]
    )


def test_validate_duplicates_classifies_all_duplicate_cases(
    validation_service,
):
    raw = pd.DataFrame([
        {
            "event_id": "LOGIN001",
            "customer_id": "CUST001",
            "device_id": "DEV001",
            "event_timestamp": "2026-09-10T10:00:00+07:00",
            "ip_address": "192.0.2.10",
            "location": "Bandung",
            "login_status": "Success",
        },
        {
            "event_id": " login001 ",
            "customer_id": " cust001 ",
            "device_id": " dev001 ",
            "event_timestamp": "2026-09-10T03:00:00Z",
            "ip_address": "192.0.2.10",
            "location": "Bandung",
            "login_status": "Success",
        },
        {
            "event_id": "LOGIN001",
            "customer_id": "CUST001",
            "device_id": "DEV001",
            "event_timestamp": "2026-09-10T10:00:00+07:00",
            "ip_address": "192.0.2.20",
            "location": "Jakarta",
            "login_status": "Success",
        },
        {
            "event_id": None,
            "customer_id": "CUST002",
            "device_id": "DEV002",
            "event_timestamp": "2026-09-10T10:00:00+07:00",
            "ip_address": "192.0.2.30",
            "location": "Bandung",
            "login_status": "Success",
        },
    ])

    normalized = validation_service.normalize_dataset(
        "login_events",
        raw,
    )

    result = validation_service.validate_duplicates(
        dataset_name="login_events",
        dataframe=normalized,
        source_id_column="event_id",
    )

    assert result["duplicate_status"].tolist() == [
        "unique",
        "identical_duplicate",
        "conflicting_duplicate",
        "missing_source_id",
    ]

    assert result["duplicate_action"].tolist() == [
        "accept",
        "skip",
        "quarantine",
        "quarantine",
    ]


# ============================================================
# QUARANTINE SERVICE
# ============================================================

def test_create_quarantine_records_preserves_original_raw_data(
    tmp_path,
):
    service = QuarantineService(tmp_path)

    raw = pd.DataFrame([
        {
            "event_id": " login001 ",
            "customer_id": " cust001 ",
            "ip_address": "not-an-ip",
        },
        {
            "event_id": "LOGIN002",
            "customer_id": "CUST002",
            "ip_address": "192.0.2.10",
        },
    ])

    validated = raw.copy()
    validated["reference_issues"] = [
        ["invalid_ip_address", "unknown_customer_reference"],
        [],
    ]

    records = service.create_quarantine_records(
        dataframe=validated,
        raw_dataframe=raw,
        source_file="login_events.csv",
        source_record_id_column="event_id",
    )

    assert len(records) == 1
    assert records.loc[0, "source_row_number"] == 2
    assert records.loc[0, "source_record_id"] == " login001 "

    raw_record = json.loads(records.loc[0, "raw_record"])

    assert raw_record["event_id"] == " login001 "
    assert raw_record["customer_id"] == " cust001 "

    reasons = json.loads(records.loc[0, "rejection_reasons"])

    assert "invalid_ip_address" in reasons
    assert "unknown_customer_reference" in reasons

    # The original input must remain unchanged.
    assert raw.loc[0, "event_id"] == " login001 "


def test_create_quarantine_records_rejects_mismatched_indexes(
    tmp_path,
):
    service = QuarantineService(tmp_path)

    validated = pd.DataFrame({
        "event_id": ["LOGIN001"],
        "reference_issues": [["invalid_record"]],
    })

    raw = pd.DataFrame({
        "event_id": ["LOGIN001"],
    }, index=[5])

    with pytest.raises(ValueError, match="matching indexes"):
        service.create_quarantine_records(
            dataframe=validated,
            raw_dataframe=raw,
            source_file="login_events.csv",
            source_record_id_column="event_id",
        )


def test_save_quarantine_retains_existing_and_replaces_same_source_row(
    tmp_path,
):
    service = QuarantineService(tmp_path)

    first_records = pd.DataFrame([
        {
            "source_file": "login_events.csv",
            "source_row_number": 2,
            "source_record_id": "LOGIN001",
            "rejection_reasons": '["invalid_ip_address"]',
            "quarantined_at": "2026-12-01T00:00:00+00:00",
            "raw_record": '{"event_id":"LOGIN001"}',
        },
        {
            "source_file": "login_events.csv",
            "source_row_number": 3,
            "source_record_id": "LOGIN002",
            "rejection_reasons": '["unknown_customer_reference"]',
            "quarantined_at": "2026-12-01T00:00:00+00:00",
            "raw_record": '{"event_id":"LOGIN002"}',
        },
    ])

    output_path = service.save_quarantine(
        "login_events",
        first_records,
    )

    assert output_path.exists()

    updated_records = pd.DataFrame([
        {
            "source_file": "login_events.csv",
            "source_row_number": 2,
            "source_record_id": "LOGIN001",
            "rejection_reasons": '["conflicting_duplicate"]',
            "quarantined_at": "2026-12-02T00:00:00+00:00",
            "raw_record": '{"event_id":"LOGIN001","updated":true}',
        },
    ])

    service.save_quarantine(
        "login_events",
        updated_records,
    )

    saved = pd.read_csv(output_path, dtype="string")

    assert len(saved) == 2

    row_2 = saved[saved["source_row_number"] == "2"].iloc[0]
    row_3 = saved[saved["source_row_number"] == "3"].iloc[0]

    assert "conflicting_duplicate" in row_2["rejection_reasons"]
    assert "unknown_customer_reference" in row_3["rejection_reasons"]


# ============================================================
# DATA CLEANING SERVICE
# ============================================================

def test_create_cleaned_dataset_accepts_only_valid_unique_records(
    tmp_path,
):
    service = DataCleaningService(tmp_path)

    raw = pd.DataFrame([
        {
            "customer_id": " cust001 ",
            "full_name": "Valid Customer",
            "email": "valid@example.com",
            "phone_number": "081234567890",
            "registration_date": "2026-08-01T10:00:00+07:00",
            "account_status": "Active",
            "legacy_blocked": "false",
        },
        {
            "customer_id": "CUST002",
            "full_name": "Invalid Customer",
            "email": "invalid@example.com",
            "phone_number": "081234567891",
            "registration_date": "2026-08-01T10:00:00+07:00",
            "account_status": "Active",
            "legacy_blocked": "true",
        },
        {
            "customer_id": "CUST003",
            "full_name": "Duplicate Customer",
            "email": "duplicate@example.com",
            "phone_number": "081234567892",
            "registration_date": "2026-08-01T10:00:00+07:00",
            "account_status": "Active",
            "legacy_blocked": "false",
        },
    ])

    normalized = DataValidationService().normalize_dataset(
        "customer_profiles",
        raw,
    )

    normalized["validation_issues"] = [
        [],
        ["invalid_boolean:legacy_blocked"],
        [],
    ]

    normalized["reference_issues"] = [
        [],
        [],
        [],
    ]

    normalized["duplicate_action"] = [
        "accept",
        "accept",
        "skip",
    ]

    cleaned, summary = service.create_cleaned_dataset(
        "customer_profiles",
        normalized,
    )

    assert len(cleaned) == 1
    assert cleaned.loc[0, "customer_id"] == "CUST001"
    assert cleaned.loc[0, "legacy_blocked"] == False

    assert summary == {
        "dataset_name": "customer_profiles",
        "records_read": 3,
        "records_accepted": 1,
        "records_rejected": 1,
        "duplicates_skipped": 1,
    }


def test_save_cleaned_dataset_creates_output_file(tmp_path):
    service = DataCleaningService(tmp_path)

    cleaned = pd.DataFrame([
        {
            "customer_id": "CUST001",
            "full_name": "Test Customer",
        }
    ])

    output_path = service.save_cleaned_dataset(
        "customer_profiles",
        cleaned,
    )

    assert output_path.exists()

    saved = pd.read_csv(output_path, dtype="string")

    assert len(saved) == 1
    assert saved.loc[0, "customer_id"] == "CUST001"



def test_integrated_validation_quarantine_and_cleaning_pipeline(
    tmp_path,
):
    """Tests the complete validation, quarantine, and cleaning flow."""

    validation_service = DataValidationService()

    quarantine_service = QuarantineService(
        tmp_path / "quarantine"
    )

    cleaning_service = DataCleaningService(
        tmp_path / "processed"
    )

    # Four records:
    # 1. Valid login event.
    # 2. Unknown customer.
    # 3. Invalid IP address.
    # 4. Identical duplicate of record 1.
    raw = pd.DataFrame([
        {
            "event_id": "LOGIN001",
            "customer_id": "CUST001",
            "device_id": "DEV001",
            "event_timestamp": "2026-09-10T10:00:00+07:00",
            "ip_address": "192.0.2.10",
            "location": "Bandung",
            "login_status": "Success",
        },
        {
            "event_id": "LOGIN002",
            "customer_id": "UNKNOWN001",
            "device_id": "DEV001",
            "event_timestamp": "2026-09-10T11:00:00+07:00",
            "ip_address": "192.0.2.20",
            "location": "Jakarta",
            "login_status": "Success",
        },
        {
            "event_id": "LOGIN003",
            "customer_id": "CUST001",
            "device_id": "DEV001",
            "event_timestamp": "2026-09-10T12:00:00+07:00",
            "ip_address": "invalid-ip",
            "location": "Bandung",
            "login_status": "Success",
        },
        {
            "event_id": "LOGIN001",
            "customer_id": "CUST001",
            "device_id": "DEV001",
            "event_timestamp": "2026-09-10T10:00:00+07:00",
            "ip_address": "192.0.2.10",
            "location": "Bandung",
            "login_status": "Success",
        },
    ])

    # Step 1: Normalize source records.
    normalized = validation_service.normalize_dataset(
        "login_events",
        raw,
    )

    # Step 2: Validate individual fields.
    validated = validation_service.validate_record_fields(
        "login_events",
        normalized,
    )

    # Step 3: Validate customer and device references.
    validated = validation_service.validate_references(
        dataset_name="login_events",
        dataframe=validated,
        customer_profiles=make_customer_profiles(),
        devices=make_devices(),
    )

    # Step 4: Detect duplicates.
    validated = validation_service.validate_duplicates(
        dataset_name="login_events",
        dataframe=validated,
        source_id_column="event_id",
    )

    # Step 5: Combine all rejection reasons.
    all_rejection_reasons = []

    for _, row in validated.iterrows():
        reasons = []

        reasons.extend(row["validation_issues"])
        reasons.extend(row["reference_issues"])

        if row["duplicate_status"] in {
            "missing_source_id",
            "conflicting_duplicate",
        }:
            reasons.extend(row["duplicate_issues"])

        all_rejection_reasons.append(
            list(dict.fromkeys(reasons))
        )

    # Step 6: Create and save quarantine records.
    quarantine_input = validated.assign(
        reference_issues=all_rejection_reasons
    )

    quarantine_records = (
        quarantine_service.create_quarantine_records(
            dataframe=quarantine_input,
            raw_dataframe=raw,
            source_file="login_events.csv",
            source_record_id_column="event_id",
            rejection_reasons_column="reference_issues",
        )
    )

    quarantine_path = quarantine_service.save_quarantine(
        "login_events",
        quarantine_records,
    )

    # Step 7: Create cleaned dataset.
    cleaned, summary = cleaning_service.create_cleaned_dataset(
        "login_events",
        validated,
    )

    # Verify quarantine results.
    assert len(quarantine_records) == 2
    assert quarantine_path.exists()

    quarantined_ids = set(
        quarantine_records["source_record_id"]
    )

    assert quarantined_ids == {"LOGIN002", "LOGIN003"}

    quarantine_reasons = {
        record_id: json.loads(reasons)
        for record_id, reasons in zip(
            quarantine_records["source_record_id"],
            quarantine_records["rejection_reasons"],
        )
    }

    assert (
        "unknown_customer_reference"
        in quarantine_reasons["LOGIN002"]
    )

    assert (
        "invalid_ip_address"
        in quarantine_reasons["LOGIN003"]
    )

    # Verify cleaned dataset.
    assert len(cleaned) == 1
    assert cleaned.loc[0, "event_id"] == "LOGIN001"

    # Verify processing summary.
    assert summary == {
        "dataset_name": "login_events",
        "records_read": 4,
        "records_accepted": 1,
        "records_rejected": 2,
        "duplicates_skipped": 1,
    }


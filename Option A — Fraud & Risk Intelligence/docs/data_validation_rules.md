
# RiskLens Data Validation Rules

## 1. Purpose

This document defines the validation, normalization, duplicate handling,
referential integrity, and quarantine rules used by the RiskLens
data ingestion pipeline.

The purpose is to ensure that source datasets are validated consistently
before being used for feature engineering, risk scoring, and anomaly
detection.

## 2. Data Sources

RiskLens processes five synthetic CSV datasets:

| Dataset | Expected Records |
|---|---:|
| customer_profiles.csv | 300 |
| devices.csv | 40–60 |
| login_events.csv | 1,500–3,000 |
| transactions.csv | 2,000–5,000 |
| reviewed_outcomes.csv | 30–60 |

Activity period:
2026-09-01 00:00:00 WIB to 2026-11-01 00:00:00 WIB.

Review period:
2026-11-02 00:00:00 WIB to 2026-12-01 00:00:00 WIB.

Raw source files must remain unchanged.

## 3. Validation Pipeline

The validation pipeline follows these stages:

1. Load source CSV files.
2. Validate file structure and required columns.
3. Normalize identifiers and data representations.
4. Validate required fields and data types.
5. Validate categorical values and numeric constraints.
6. Validate timestamps and observation periods.
7. Validate customer and device references.
8. Detect duplicate records and conflicting identifiers.
9. Separate accepted and quarantined records.
10. Generate a batch validation report.

## 4. General Validation Rules

### 4.1 Required Columns

Every dataset must contain all columns defined in the data dictionary.

A missing required column is considered a dataset-level structural error.

The pipeline must report the error instead of silently continuing
with an incomplete schema.

### 4.2 Missing Values

Required identifiers and required business fields must not be empty.

Missing source identifiers must be quarantined.

### 4.3 Identifier Normalization

Identifiers are normalized before duplicate detection
and referential integrity checks.

Normalization:
- Trim leading and trailing whitespace.
- Convert identifiers to uppercase.
- Preserve the normalized identifier separately from raw source data.

### 4.4 Timestamp Normalization

Supported source formats include:
- UTC ISO 8601 timestamps with Z suffix.
- Local WIB ISO 8601 timestamps with +07:00 offset.

All valid timestamps must be converted to timezone-aware UTC values.

Invalid or unparseable timestamps must be quarantined.

### 4.5 Numeric Validation

Transaction amount must:
- Be convertible to a numeric value.
- Be greater than zero.

Negative, zero, and non-numeric transaction amounts are invalid.

### 4.6 Categorical Validation

Categorical fields must match their allowed values.

Unknown values must not be silently mapped to another category.

## 5. Dataset-Specific Rules

### 5.1 customer_profiles.csv

| Field | Rule |
|---|---|
| customer_id | Required, normalized, unique |
| full_name | Required, non-empty |
| email | Required, non-empty |
| phone_number | Required, non-empty |
| registration_date | Required, valid timestamp |
| account_status | Active, Inactive, Suspended |
| legacy_blocked | Boolean |

`legacy_blocked` must not be treated as a fraud ground-truth label.

### 5.2 devices.csv

| Field | Rule |
|---|---|
| device_id | Required, normalized, unique |
| device_type | Smartphone, Tablet, Desktop, Laptop |
| operating_system | Android, iOS, Windows, macOS |
| browser | Chrome, Safari, Firefox, Edge |
| first_seen_at | Required, valid timestamp |

Device first-seen timestamps may occur during the activity period.

### 5.3 login_events.csv

| Field | Rule |
|---|---|
| event_id | Required, normalized, unique |
| customer_id | Required, existing customer |
| device_id | Required, existing device |
| event_timestamp | Required, valid, within activity period |
| ip_address | Required, valid IPv4 address |
| location | Required, non-empty |
| login_status | Success or Failed |

### 5.4 transactions.csv

| Field | Rule |
|---|---|
| transaction_id | Required, normalized, unique |
| customer_id | Required, existing customer |
| device_id | Required, existing device |
| transaction_timestamp | Required, valid, within activity period |
| amount | Numeric and greater than zero |
| transaction_type | Transfer, Payment, TopUp, Withdrawal |
| transaction_status | Success, Failed, Pending |
| merchant_id | Required, non-empty |

Failed and Pending transactions remain valid activity records
when all other validation rules pass.

### 5.5 reviewed_outcomes.csv

| Field | Rule |
|---|---|
| review_id | Required, normalized, unique |
| customer_id | Required, existing customer |
| review_timestamp | Required, valid, within review period |
| outcome | confirmed_fraud, confirmed_legitimate, inconclusive |
| analyst_note | Optional text |

Reviewed outcomes are reserved for evaluation.
They must not be used as input features or direct risk-scoring rules.

## 6. Referential Integrity

The following references must exist:

- login_events.customer_id -> customer_profiles.customer_id
- login_events.device_id -> devices.device_id
- transactions.customer_id -> customer_profiles.customer_id
- transactions.device_id -> devices.device_id
- reviewed_outcomes.customer_id -> customer_profiles.customer_id

Activity timestamps must not precede the referenced device's first_seen_at.

Records with unresolved references or temporal inconsistencies
must be quarantined.

## 7. Duplicate Handling

Duplicate handling uses stable source identifiers.

| Condition | Action |
|---|---|
| Missing source identifier | Quarantine |
| Same identifier and identical normalized content | Skip duplicate |
| Same identifier and conflicting content | Quarantine conflicting record |

Exact duplicate records must not be stored more than once.

Re-running ingestion with the same source data must not create
additional stored records.

## 8. Quarantine Requirements

Every quarantined record must preserve:

- source_file
- source_row_number
- source_record_id, if available
- rejection_reasons
- quarantined_at
- raw_record

Multiple rejection reasons may be attached to one record.

Raw source CSV files must remain unchanged.

## 9. Batch Validation Summary

Each batch must report:

- records_read
- records_accepted
- records_rejected
- records_updated
- duplicates_skipped

The report must also identify the source dataset and validation errors.

Counts must be reconcilable without silently dropping records.

## 10. Data Integrity Principles

1. Raw source data is immutable.
2. Invalid records must be quarantined, not silently dropped.
3. Unknown categorical values must not be automatically reclassified.
4. Timestamp values must be timezone-aware and normalized to UTC.
5. Reviewed outcomes must remain separate from feature generation.
6. `legacy_blocked` must not be used as fraud ground truth.
7. Missing historical evidence must not automatically be interpreted as zero.
8. Ingestion must be idempotent.


## 11. Baseline Validation and Cleaning Results

The baseline source files contain 5,397 records. The completed validation and cleaning process produced:

| Dataset | Records Read | Accepted/Cleaned | Rejected | Exact Duplicates Skipped |
|---|---:|---:|---:|---:|
| `customer_profiles` | 300 | 300 | 0 | 0 |
| `devices` | 50 | 50 | 0 | 0 |
| `login_events` | 2,001 | 1,995 | 5 | 1 |
| `transactions` | 3,001 | 2,994 | 6 | 1 |
| `reviewed_outcomes` | 45 | 45 | 0 | 0 |
| **Total** | **5,397** | **5,384** | **11** | **2** |

The 11 rejected records are preserved in quarantine. They include missing source identifiers, unknown customer/device references, invalid categories, invalid timestamps, and one non-positive transaction amount. A single record may have more than one rejection reason.

The baseline raw data contains one `login_status = Unknown`, one `transaction_status = Reversed`, and one transaction amount of `-50000`. These values fail the implemented category/amount rules and are not included in the cleaned datasets.

Timestamp validation in the baseline found 2,000 valid and 1 invalid login timestamps, 3,000 valid and 1 invalid transaction timestamps, and 45 valid reviewed-outcome timestamps. No activity timestamp was outside the configured activity period.

## 12. Database Ingestion Semantics

Data ingestion runs after cleaning and reads the five processed CSV files in foreign-key dependency order.

Current behavior:
- New primary key: insert.
- Existing primary key with identical mapped values: skip as duplicate.
- Existing primary key with conflicting values: quarantine as `conflicting_existing_record`.
- Existing database records are not overwritten or updated.
- `ingestion_batches.records_updated` is currently set to `0`.

Therefore, the implemented behavior is idempotent insert/skip/conflict handling, not an update-based upsert.

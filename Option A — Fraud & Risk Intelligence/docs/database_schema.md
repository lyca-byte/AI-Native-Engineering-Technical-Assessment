
# RiskLens Database Schema Design

## 1. Overview

RiskLens uses SQLite as its persistent database and
SQLAlchemy ORM for database operations.

The database stores cleaned customer, device, login,
transaction, and investigation outcome records.

It also stores ingestion batch metadata to support
monitoring and auditing of data ingestion processes.

## 2. Database Tables

### 2.1 customer_profiles

Purpose:
Stores customer profile information.

Primary Key:
- customer_id

Columns:
- customer_id
- full_name
- email
- phone_number
- registration_date
- account_status
- legacy_blocked

### 2.2 devices

Purpose:
Stores registered device information.

Primary Key:
- device_id

Columns:
- device_id
- device_type
- operating_system
- browser
- first_seen_at

### 2.3 login_events

Purpose:
Stores customer login activity.

Primary Key:
- event_id

Foreign Keys:
- customer_id -> customer_profiles.customer_id
- device_id -> devices.device_id

Columns:
- event_id
- customer_id
- device_id
- event_timestamp
- ip_address
- location
- login_status

### 2.4 transactions

Purpose:
Stores customer transaction activity.

Primary Key:
- transaction_id

Foreign Keys:
- customer_id -> customer_profiles.customer_id
- device_id -> devices.device_id

Columns:
- transaction_id
- customer_id
- device_id
- transaction_timestamp
- amount
- transaction_type
- transaction_status
- merchant_id

### 2.5 reviewed_outcomes

Purpose:
Stores investigation outcomes for evaluation.

Primary Key:
- review_id

Foreign Keys:
- customer_id -> customer_profiles.customer_id

Columns:
- review_id
- customer_id
- review_timestamp
- outcome
- analyst_note

Important:
Reviewed outcomes must not be used as input features
or rule-based scoring evidence.

### 2.6 ingestion_batches

Purpose:
Tracks the execution and results of data ingestion.

Primary Key:
- id

Columns:
- id
- dataset_name
- started_at
- completed_at
- records_read
- records_accepted
- records_rejected
- records_updated
- duplicates_skipped
- status

## 3. Database Integrity

- Every dataset uses its source identifier as its primary key.
- Activity records must reference existing customers.
- Login and transaction records must reference existing devices.
- Reviewed outcomes must reference existing customers.
- Duplicate source identifiers must not create duplicate records.
- Raw CSV files must remain unchanged.
- Database timestamps must follow the UTC storage convention.

## 4. Ingestion Principles

- Only cleaned CSV datasets are ingested.
- Ingestion must be idempotent.
- Re-running ingestion must not create duplicate records.
- Existing records may be updated when their source data changes.
- Ingestion results must be recorded in ingestion_batches.
- Reviewed outcomes remain separate from feature and scoring inputs.

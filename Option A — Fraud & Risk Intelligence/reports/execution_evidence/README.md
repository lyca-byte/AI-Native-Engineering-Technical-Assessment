# RiskLens — Execution Evidence

## 1. Purpose

This directory contains representative execution evidence collected during the implementation and testing of RiskLens.

The evidence demonstrates the execution results of the main system components, including dataset generation, data validation, persistence, risk scoring, anomaly detection, evaluation, API, security, and investigation dashboard.

The evidence consists of test execution outputs, validation summaries, model metadata, and other relevant artifacts. It is intended to support verification of the implemented functionality and the assessment requirements.

## 2. Evidence Directory Structure

```text
execution_evidence/
├── 01_dataset_generation/
│   └── dataset_inventory.txt
├── 02_data_validation/
│   ├── validation_summary.txt
│   └── quarantine_source_row_summary.csv
├── 03_data_persistence/
│   ├── feature_persistence_test.txt
│   └── ingestion_pipeline_test.txt
├── 04_risk_scoring/
│   ├── risk_scoring_pipeline_test.txt
│   └── real_data_risk_scoring_test.txt
├── 05_anomaly_detection/
│   ├── model_artifacts.txt
│   ├── anomaly_batch_persistence_test.txt
│   └── anomaly_ranking_validation_test.txt
├── 06_evaluation/
│   ├── evaluation_metrics.txt
│   ├── false_negative_analysis.txt
│   ├── false_positive_analysis.txt
│   └── method_comparison.txt
├── 07_api/
│   ├── api_success_validation_test.txt
│   ├── authentication_authorization_test.txt
│   └── safe_error_handling_test.txt
├── 08_security/
│   ├── password_security.txt
│   ├── authentication_session_csrf.txt
│   └── session_middleware_integrity.txt
└── 09_dashboard/
    └── dashboard_page_smoke_test.txt
```

## 3. Evidence Description

### 3.1 Dataset Generation

**Directory:** `01_dataset_generation/`

**File:** `dataset_inventory.txt`

Contains the inventory of generated raw and processed datasets, including record counts, column information, and SHA-256 hashes.

The synthetic dataset contains:

- 300 customer profiles.
- 50 devices.
- 2,001 login event records.
- 3,001 transaction records.
- 45 reviewed outcomes.

The dataset covers September–October 2026 activity, with reviewed outcomes recorded in November 2026.

The inventory was captured from existing artifacts. The dataset generator was not rerun solely to collect this evidence.

### 3.2 Data Validation

**Directory:** `02_data_validation/`

Files:

- `validation_summary.txt`
- `quarantine_source_row_summary.csv`

These files document dataset validation results and records rejected during validation.

The evidence covers missing identifiers, duplicate records, invalid timestamps, unknown customer or device references, invalid status values, and invalid transaction amounts.

The quarantine summary distinguishes physical quarantine entries from unique source records because some duplicate entries were recorded more than once.

### 3.3 Data Persistence

**Directory:** `03_data_persistence/`

Files:

- `feature_persistence_test.txt`
- `ingestion_pipeline_test.txt`

These tests verify:

- Database schema and expected tables.
- Foreign-key enforcement.
- Initial ingestion and record insertion.
- Idempotent ingestion on repeated execution.
- Handling of conflicting records.
- Feature snapshot persistence.
- Updating an existing snapshot without creating duplicates.
- Creating a separate snapshot for a different `as_of` timestamp.
- Rejection of invalid or incomplete feature data.

The ingestion pipeline test uses an isolated temporary SQLite database and temporary directories. It does not rely on modifying the project's existing database.

### 3.4 Risk Scoring

**Directory:** `04_risk_scoring/`

Files:

- `risk_scoring_pipeline_test.txt`
- `real_data_risk_scoring_test.txt`

These tests verify the deterministic rule-based scoring pipeline and its execution against the synthetic customer dataset.

The evidence covers the five implemented risk rules, score aggregation, score categories, reason codes, and insufficient evidence handling.

The real-data test processes 300 customers and produces 1,500 rule evaluations.

### 3.5 Anomaly Detection

**Directory:** `05_anomaly_detection/`

Files:

- `model_artifacts.txt`
- `anomaly_batch_persistence_test.txt`
- `anomaly_ranking_validation_test.txt`

These files document the trained Isolation Forest model, its configuration, artifact integrity information, batch scoring, persistence, and ranking validation.

The saved model uses:

- Algorithm: Isolation Forest.
- Model version: `iforest_v1.0`.
- Feature pipeline version: `feature_pipeline_v1.0`.
- Training records: 300.
- Input features: 7.
- Number of estimators: 200.
- Random state: 42.

The batch execution evidence verifies that the existing saved model is loaded and used without retraining it.

The ranking validation evidence covers tie-breaking, duplicate customer IDs, non-finite anomaly scores, and missing required columns.

### 3.6 Evaluation

**Directory:** `06_evaluation/`

Files:

- `evaluation_metrics.txt`
- `false_negative_analysis.txt`
- `false_positive_analysis.txt`
- `method_comparison.txt`

These files contain the evaluation results for the rule-based method and Isolation Forest, including classification metrics, false-positive analysis, false-negative analysis, and ranking comparison.

The classification evaluation uses 41 binary reviewed outcomes:

- 20 confirmed fraud.
- 21 confirmed legitimate.

Four inconclusive outcomes and 255 unreviewed customers are excluded from binary classification metrics.

The evaluation results are exploratory and based on a small synthetic reviewed dataset. They must not be interpreted as evidence of real-world fraud detection performance.

### 3.7 API

**Directory:** `07_api/`

Files:

- `api_success_validation_test.txt`
- `authentication_authorization_test.txt`
- `safe_error_handling_test.txt`

These tests verify API behavior, including:

- Successful API requests.
- Input validation.
- Unknown customer handling.
- Authentication and authorization.
- CSRF protection.
- Safe error responses.
- Validation error sanitization.
- Analyst note validation.

### 3.8 Security

**Directory:** `08_security/`

Files:

- `password_security.txt`
- `authentication_session_csrf.txt`
- `session_middleware_integrity.txt`

These tests verify:

- PBKDF2-HMAC-SHA256 password hashing.
- Password verification and rejection of invalid credentials.
- Random salt generation.
- Analyst authentication.
- Session creation and clearing.
- CSRF token validation.
- Session cookie security attributes.
- Rejection of tampered signed session cookies.

The security implementation is designed for the assessment's local synthetic-data environment. It does not represent a complete production security certification.

### 3.9 Investigation Dashboard

**Directory:** `09_dashboard/`

**File:** `dashboard_page_smoke_test.txt`

Contains dashboard smoke-test results covering:

- Redirecting unauthenticated dashboard requests to the login page.
- Login page availability and CSRF token presence.
- Analyst login and session establishment.
- Authenticated dashboard access.
- Cache-control behavior.
- Authenticated customer detail access.
- Dashboard JavaScript availability.
- Customer detail JavaScript availability.
- Dashboard stylesheet availability.

The recorded result is **9 checks passed and 0 failed**.

The investigation review submission and persistence workflow was also manually verified through the browser during Phase 10. That manual verification is separate from the nine automated smoke checks recorded in this directory.

## 4. Test Execution Summary

| Evidence area | Recorded result |
|---|---:|
| Dataset generation | Inventory captured |
| Data validation | Validation and quarantine evidence captured |
| Data persistence | Ingestion and feature persistence tests passed |
| Risk scoring | Pipeline and real-data tests passed |
| Anomaly detection | Batch, persistence, and ranking tests passed |
| Evaluation | Metrics and analysis tests passed |
| API | 51 tests passed |
| Security | 21 tests passed |
| Dashboard | 9 checks passed |

The test outputs contain their respective execution details and results. Refer to the individual files for exact test counts, execution times, warnings, and command outputs.

## 5. Overall Regression Test

The final regression test for Phase 12 was executed using:

```powershell
python -m pytest -v
```

Recorded result:

- Tests collected: 300.
- Passed: 300.
- Failed: 0.
- Skipped: 0.
- Warnings: 1.
- Execution time: 37.83 seconds.


## 6. Evidence Integrity and Limitations

- Evidence files represent actual recorded execution results.
- Raw synthetic datasets were not regenerated solely for evidence collection.
- Persistence tests use isolated temporary databases where applicable.
- The saved Isolation Forest model was reused for batch execution evidence; the evidence collection did not require retraining.
- Synthetic evaluation results are limited by the small number of reviewed outcomes.
- Risk scores and anomaly scores are prioritization signals, not proof of fraud.
- A passing test suite demonstrates the tested behavior under the tested conditions; it does not guarantee the absence of all defects or security vulnerabilities.

## 7. Related Documentation

For additional implementation details, refer to:

- `docs/prd.md` — Product Requirements Document.
- `docs/data_dictionary.md` — Dataset and field definitions.
- `docs/data_validation_rules.md` — Data validation rules.
- `docs/database_schema.md` — Database schema.
- `docs/feature_engineering_design.md` — Feature engineering design.
- `docs/risk_scoring_design.md` — Rule-based risk scoring design.
- `docs/anomaly_detection_design.md` — Anomaly detection design.
- `docs/evaluation_limitations.md` — Evaluation methodology and limitations.
- `docs/security_design.md` — Security design.
- `docs/investigation_dashboard_design.md` — Investigation dashboard design.

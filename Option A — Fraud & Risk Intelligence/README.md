# RiskLens — Digital Wallet Fraud Risk Investigation System

RiskLens is a batch-oriented fraud risk investigation prototype for a synthetic digital wallet environment. It combines transparent rule-based risk scoring with Isolation Forest anomaly detection to help analysts prioritize customers for further investigation.

RiskLens is a decision-support tool. A high risk score or an anomaly is **not proof of fraud**, and neither method produces a calibrated probability of fraud. Investigation decisions remain the responsibility of an authorized analyst.

## 1. Key Features

- Synthetic customer, device, login, transaction, and reviewed-outcome datasets.
- Data validation, normalization, duplicate detection, and quarantine of rejected records.
- Persistent SQLite storage and idempotent batch ingestion.
- Point-in-time customer features using explicit UTC `as_of` timestamps and bounded time windows.
- Deterministic rule-based risk scoring with scores from 0–100, reason codes, and evidence.
- Isolation Forest anomaly detection and customer ranking.
- Comparison of the two methods.
- FastAPI endpoints and an HTML investigation dashboard.
- Analyst login, signed sessions, CSRF protection for form-based actions, and safer API error responses.
- Automated tests covering data quality, feature engineering, scoring, evaluation, API behavior, security, and investigation workflows.

## 2. Technology Stack

| Area | Technology |
|---|---|
| Language | Python 3.10+ |
| Data processing | Pandas, NumPy |
| Synthetic data | Faker |
| Database / ORM | SQLite, SQLAlchemy |
| API | FastAPI, Uvicorn |
| Validation | Pydantic |
| Dashboard | HTML, CSS, JavaScript, Jinja2 |
| Machine learning | scikit-learn, Isolation Forest |
| Model persistence | joblib |
| Authentication support | itsdangerous, PBKDF2-HMAC password hashing |
| Testing | pytest, httpx |

## 3. Repository Structure

```text
.
├── app/
│   ├── anomaly_detection/    # Isolation Forest training, scoring, ranking, persistence
│   ├── api/                  # API services, schemas, and route handlers
│   ├── core/                 # Configuration, authentication, and security helpers
│   ├── database/             # SQLAlchemy engine, base, and database initialization
│   ├── evaluation/           # Batch evaluation, metrics, FP/FN analysis, method comparison
│   ├── feature_engineering/  # Point-in-time feature calculation and persistence
│   ├── models/               # SQLAlchemy ORM models
│   ├── risk_scoring/         # Rule evaluation and risk score aggregation
│   ├── services/             # Data validation, cleaning, quarantine, and ingestion
│   ├── static/               # Dashboard CSS and JavaScript
│   ├── templates/            # Jinja2 HTML templates
│   ├── web/                  # Dashboard and customer detail page routes
│   └── main.py               # FastAPI application entry point
├── data/
│   ├── raw/                  # Original synthetic CSV files
│   ├── processed/            # Cleaned CSV files
│   └── quarantine/           # Rejected and conflicting records
├── docs/                     # PRD, design notes, data documentation, limitations
├── models/
│   └── anomaly_detector/     # Isolation Forest model and model configuration
├── reports/                  # Dataset summaries and data quality report
├── scripts/                  # Dataset generation, password hash, model training, diagnostics
├── tests/                    # Automated tests
├── .env.example              # Safe configuration template
├── requirements.txt
└── README.md
```

## 4. Requirements

- Windows, Linux, or macOS.
- Python 3.10 or later.
- Git.
- PowerShell examples below are written for Windows.

Run commands from the repository root unless stated otherwise.

## 5. Installation

### 5.1 Clone the repository

```powershell
git clone <repository-url>
cd "<repository-folder>"
```

Replace the placeholders with the actual repository URL and folder name.

### 5.2 Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script activation, use an appropriate execution-policy setting for your environment or activate the virtual environment using another supported shell.

### 5.3 Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 5.4 Configure environment variables

Create a local `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set the following values:

| Variable | Purpose |
|---|---|
| `RISK_LENS_ENV` | Application environment, normally `development` locally. |
| `RISK_LENS_SECRET_KEY` | Secret used to sign session cookies. Must be unique and private. |
| `RISK_LENS_ANALYST_USERNAME` | Analyst login username. |
| `RISK_LENS_ANALYST_PASSWORD_HASH` | PBKDF2-HMAC password hash, not the plain-text password. |
| `RISK_LENS_SESSION_MAX_AGE` | Session lifetime in seconds; default is `3600`. |
| `RISK_LENS_COOKIE_SECURE` | Set to `true` when served over HTTPS. Keep `false` for local HTTP development. |
| `DATABASE_URL` | Optional database URL. If omitted, RiskLens uses `data/risklens.db`. |

Generate a session signing key:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy the generated value into `RISK_LENS_SECRET_KEY`.

Generate the analyst password hash:

```powershell
python scripts/generate_password_hash.py
```

The script prompts for the password twice and prints the resulting hash. Copy that hash into `RISK_LENS_ANALYST_PASSWORD_HASH`. The password itself is not written to the terminal.

Do not commit `.env`, share its contents, or place real credentials in source code. Use a strong, unique analyst password.

## 6. Data, Database, and Model Artifacts

### 6.1 Synthetic datasets

The project contains five synthetic CSV datasets:

- `customer_profiles.csv`
- `devices.csv`
- `login_events.csv`
- `transactions.csv`
- `reviewed_outcomes.csv`

The four activity datasets cover September–October 2026. Reviewed outcomes are dated after the activity period. The generator uses a fixed random seed (`42`) for reproducibility.

To regenerate the raw synthetic datasets:

```powershell
python scripts/generate_synthetic_data.py
```

**Warning:** this command writes generated CSV files into `data/raw/`. Do not run it if you need to preserve local changes to those files.

The repository also contains cleaned CSV files under `data/processed/`. The data validation, cleaning, quarantine, and ingestion implementation is under `app/services/`.

### 6.2 Database

The application uses SQLite by default:

```text
data/risklens.db
```

Create the database tables with:

```powershell
python -m app.database.init_db
```

This command creates tables that do not already exist. It does not populate them with customer activity or calculate feature snapshots.

The ingestion service is implemented in `app/services/data_ingestion_service.py`. Its `ingest_all_datasets()` function ingests the five cleaned datasets in foreign-key dependency order and records batch summaries. The service currently does not provide a dedicated command-line wrapper.

**Fresh-clone setup note:** the local SQLite database is a generated runtime artifact and is not listed among the tracked Git data files. Creating the schema alone is therefore not enough to reproduce the populated local environment. The cleaned CSVs are tracked, but database ingestion and feature-snapshot preparation must also be performed before the dashboard and scoring workflows have the expected data. Do not assume that cloning the repository automatically provides the populated database.

### 6.3 Isolation Forest model

The trained model artifact is:

```text
models/anomaly_detector/isolation_forest.joblib
```

Its accompanying configuration is:

```text
models/anomaly_detector/model_config.json
```

The model is already trained in the prepared project environment. Normal application scoring loads the saved model; it does not retrain the model on every request.

The binary `.joblib` model is a local generated artifact and is not listed among the tracked Git model files. A fresh clone therefore needs the matching model artifact supplied separately or needs to run the feature preparation and training workflow before Isolation Forest scoring can work.

To train and save the model after the database has been populated with the required feature snapshots:

```powershell
python scripts/train_anomaly_model.py
```

The default training cutoff is `2026-10-31T17:00:00+00:00`. A timezone-aware ISO 8601 cutoff can be supplied explicitly:

```powershell
python scripts/train_anomaly_model.py --as-of "2026-10-31T17:00:00+00:00"
```

Training is a deliberate operation. Do not run it merely to start the application, and do not change the cutoff without understanding the point-in-time evaluation design.

## 7. Run the Application

With dependencies and `.env` configured, start the FastAPI application:

```powershell
python -m uvicorn app.main:app --reload
```

Open these URLs in a browser:

| URL | Purpose |
|---|---|
| `http://127.0.0.1:8000/login` | Analyst login page. |
| `http://127.0.0.1:8000/dashboard` | Investigation dashboard; requires login. |
| `http://127.0.0.1:8000/docs` | Interactive FastAPI API documentation. |
| `http://127.0.0.1:8000/health` | Health check. |

After successful login, the browser is redirected to the dashboard. The dashboard and customer detail pages require an authenticated analyst session.

To stop the development server, press `Ctrl+C` in the terminal.

## 8. Typical Investigation Workflow

1. Sign in using the analyst credentials configured in `.env`.
2. Review the customer investigation queue on the dashboard.
3. Open a customer detail page to inspect profile information, activity, risk results, reason codes, and supporting evidence.
4. Review the available method comparison where appropriate.
5. Record an investigation status and analyst note through the review workflow.
6. Revisit the customer detail page to see the saved investigation review.

The analyst's investigation review is operational workflow data. It is distinct from `reviewed_outcomes.csv`, which is an evaluation-only dataset. Do not treat the evaluation labels as model inputs or as live investigation decisions.

## 9. API Overview

The API routes are defined under `app/api/routes/`. The following endpoints are available in the application:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Application health check. |
| `GET` | `/api/customers` | Retrieve customer records. |
| `GET` | `/api/customers/{customer_id}` | Retrieve a customer detail record. |
| `GET` | `/api/customers/{customer_id}/risk` | Retrieve customer risk results. |
| `GET` | `/api/review-queue` | Retrieve the investigation queue. |
| `POST` | `/api/customers/{customer_id}/reviews` | Save an analyst investigation review. |
| `GET` | `/api/method-comparison` | Compare Rule-Based and Isolation Forest rankings. |
| `GET` | `/api/data-quality` | Retrieve data quality information. |

Business and investigation API endpoints require analyst authentication. See `/docs` for the request parameters, response schemas, and interactive API exploration.

### Method comparison endpoint versus evaluation metrics

`GET /api/method-comparison` is a ranking comparison endpoint. It evaluates both methods using the latest available feature snapshot and returns comparison records and metadata. It is **not** the same as the reviewed-outcome classification metrics report.

To reproduce precision, recall, F1-score, accuracy, specificity, and confusion-matrix results, run the evaluation integration test described in the next section.

## 10. Run Evaluation and Tests

### 10.1 Reproduce model and rule evaluation metrics

The integration test `tests/test_evaluation_metrics_service.py` runs both batch scoring methods, compares their results, joins them with reviewed outcomes, and calculates binary classification metrics.

Run:

```powershell
python -m pytest tests/test_evaluation_metrics_service.py -v -s
```

The `-s` option displays the evaluation summary printed by the integration test.

The binary evaluation uses only customers with `confirmed_fraud` or `confirmed_legitimate` outcomes. Inconclusive and unreviewed customers are excluded.

### 10.2 Run the full automated test suite

```powershell
python -m pytest -v
```

The recorded final regression result for this project was **300 passed, 0 failed, 0 skipped**. One non-blocking deprecation warning from the Starlette TestClient / AnyIO integration was reported.

Test results can vary if the code, dependencies, database, or local artifacts have changed since that run.

## 11. Evaluation Interpretation and Limitations

The current evaluation is exploratory and must be interpreted cautiously:

- The dataset is synthetic, not real production data.
- There are 300 customers but only 45 reviewed outcomes: 20 confirmed fraud, 21 confirmed legitimate, and 4 inconclusive.
- Only 41 binary-labeled customers are used for classification metrics; 255 customers are unreviewed.
- The reviewed subset may contain selection and verification bias.
- Isolation Forest was evaluated on the same customer cohort used for training, so this is an in-sample evaluation.
- The Rule-Based score is a prioritization score, not a fraud probability.
- Isolation Forest anomaly scores and anomaly labels do not establish fraud.
- Unreviewed customers must not automatically be considered legitimate.

The previously observed evaluation results were:

| Metric | Rule-Based | Isolation Forest |
|---|---:|---:|
| True Positive | 8 | 19 |
| True Negative | 18 | 8 |
| False Positive | 3 | 13 |
| False Negative | 12 | 1 |
| Precision | 0.7273 | 0.5938 |
| Recall | 0.4000 | 0.9500 |
| F1-score | 0.5161 | 0.7308 |
| Accuracy | 0.6341 | 0.6585 |
| Specificity | 0.8571 | 0.3810 |

These metrics describe the available synthetic reviewed subset only. They are not estimates of production fraud detection performance and do not establish that one method is universally better.

For the detailed interpretation, false-positive/false-negative findings, and limitations, see:

- `docs/evaluation_limitations.md`
- `app/evaluation/`
- `tests/test_evaluation_metrics_service.py`
- `tests/test_false_positive_analysis_real_data.py`
- `tests/test_false_negative_analysis_real_data.py`
- `tests/test_method_comparison_real_data.py`

## 12. Security Notes

- Keep `.env` private and out of version control.
- Use a unique, strong session signing key.
- Store only the generated password hash in `.env`, not the plain-text password.
- Session cookies are signed to protect integrity; signing does not encrypt their contents.
- Use HTTPS and set `RISK_LENS_COOKIE_SECURE=true` in a production-like deployment.
- The current authentication design is a simple single-analyst access mechanism for this prototype. It is not a complete production identity and access management system.
- The dataset is synthetic. Do not replace it with real personal or financial data without an appropriate security, privacy, and compliance review.

## 13. Documentation

Additional project documentation is available in `docs/`, including:

- `prd.md` — Product Requirements Document.
- `data_dictionary.md` — dataset fields and descriptions.
- `data_validation_rules.md` — data validation rules.
- `database_schema.md` — database tables and relationships.
- `feature_engineering_design.md` — point-in-time feature definitions.
- `risk_scoring_design.md` — deterministic rule-based scoring.
- `anomaly_detection_design.md` — Isolation Forest design.
- `evaluation_limitations.md` — evaluation results and limitations.
- `investigation_dashboard_design.md` — dashboard workflow and design.
- `security_design.md` — authentication and security decisions.
- `documentation.md` — chronological project work log.

## 14. Intended Use

RiskLens is an assessment and portfolio prototype for exploring fraud investigation workflows, data quality controls, explainable rule-based scoring, anomaly detection, and analyst decision support.

It is not intended for autonomous account blocking, customer accusation, or production fraud decisions. Any operational use would require representative data, independent validation, stronger production security controls, monitoring, auditability, and human governance.

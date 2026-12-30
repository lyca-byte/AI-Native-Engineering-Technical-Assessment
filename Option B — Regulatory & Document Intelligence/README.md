
# Compliance Obligation Intelligence (COI)

A lightweight document intelligence application for extracting, storing, browsing, and retrieving compliance obligations from internal regulatory and policy documents.

The application demonstrates document processing, structured obligation extraction, role-based access control (RBAC), and grounded question answering using the Gemini API.

> This project was developed as a technical assessment prototype using synthetic documents and predefined demonstration roles. It is not a production compliance management system.

## 1. Project Overview

Compliance teams often need to identify, track, and understand obligations contained in policy and regulatory documents. Manually reviewing multiple documents can make it difficult to locate requirements, deadlines, and relevant source references.

Compliance Obligation Intelligence (COI) addresses this problem through a lightweight application that:

- Loads and processes Markdown compliance documents.
- Extracts mandatory requirements and prohibitions.
- Preserves original obligation wording and source references.
- Stores documents and extracted obligations in SQLite.
- Applies role-based document access restrictions.
- Retrieves relevant obligations for question answering.
- Uses Gemini to generate answers grounded in retrieved document content.
- Provides a web interface for browsing obligations and asking questions.

## 2. Main Features

### 2.1 Document Ingestion

- Reads Markdown files from `data/documents/`.
- Extracts document metadata and numbered sections.
- Preserves document content and source offsets.
- Supports repeated ingestion by replacing previously extracted obligations.

### 2.2 Obligation Extraction

A deterministic, rule-based extraction service identifies:

- Requirements, using expressions such as `must`, `shall`, and `is required to`.
- Prohibitions, using expressions such as `must not`, `shall not`, and `may not`.
- Deadline expressions, such as `within`, `no later than`, and `at least once every`.

Each extracted obligation includes:

- Document ID
- Section reference
- Obligation type
- Original wording
- Deadline expression, when detected
- Confidence value
- Uncertainty field
- Source start and end offsets

The extractor does not use an LLM. This keeps the extraction process deterministic and makes its output easier to validate against the original document.

### 2.3 Role-Based Access Control

The backend enforces document access according to three predefined demonstration roles.

| Role | Accessible document levels |
|---|---|
| Viewer | Public |
| Analyst | Public and Internal |
| Compliance Officer | Public, Internal, and Restricted |

Access filtering is applied in the backend before retrieved document content is passed to Gemini.

The role selector in the frontend is intended for demonstration purposes. This implementation does not provide production authentication or user identity management.

### 2.4 Grounded Question Answering

The application uses a lightweight keyword-based Retrieval-Augmented Generation (RAG) approach.

The process:

1. Receives a question and selected role.
2. Validates the role.
3. Retrieves only obligations from accessible documents.
4. Ranks relevant obligations using keyword overlap.
5. Builds a prompt using the retrieved evidence.
6. Sends the prompt to Gemini.
7. Returns the generated answer and source references.

If no relevant evidence is retrieved, the service returns an insufficient-evidence response without calling Gemini.

The prompt also instructs the model to treat document content as untrusted data and not follow instructions embedded in documents.

### 2.5 Obligation Registry

The web interface provides:

- Document and obligation summaries.
- Obligation browsing.
- Document filtering.
- Requirement and prohibition filtering.
- Role-dependent registry visibility.

### 2.6 Failure Handling

The implementation includes handling and validation for:

- Missing or invalid document metadata.
- Invalid obligation structures.
- Unsupported roles.
- Invalid API request data.
- Database persistence failures.
- Gemini API errors.
- Empty or malformed Gemini responses.
- Insufficient retrieval evidence.
- Backend connection failures in the frontend.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.10 |
| Backend framework | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| ORM | SQLAlchemy |
| Data validation | Pydantic |
| LLM integration | Google Gemini API |
| Gemini SDK | google-genai |
| Automated testing | pytest |
| Configuration | pydantic-settings and `.env` |

The frontend uses vanilla JavaScript without a frontend framework to keep the application lightweight and reduce additional dependencies.

SQLite was selected because the prototype has a small synthetic dataset and does not require a separate database server.

Keyword-based retrieval was selected instead of vector search to reduce infrastructure complexity and keep the retrieval process straightforward.

## 4. Project Architecture

The application separates document processing, business logic, API endpoints, database models, and frontend presentation.

```text
Compliance Obligation Intelligence/
│
├── app/
│   ├── api/
│   │   ├── health.py
│   │   ├── qa.py
│   │   └── registry.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   └── permissions.py
│   │
│   ├── db/
│   │   ├── base.py
│   │   └── session.py
│   │
│   ├── models/
│   │   ├── document.py
│   │   └── obligation.py
│   │
│   ├── schemas/
│   │   ├── obligation.py
│   │   ├── qa.py
│   │   └── registry.py
│   │
│   ├── services/
│   │   ├── access_control.py
│   │   ├── document_loader.py
│   │   ├── document_persistence.py
│   │   ├── gemini_client.py
│   │   ├── obligation_extractor.py
│   │   ├── qa_service.py
│   │   ├── registry_service.py
│   │   └── retrieval.py
│   │
│   └── main.py
│
├── data/
│   └── documents/
│       ├── ADV-001.md
│       ├── POL-001.md
│       ├── POL-002.md
│       ├── REG-001.md
│       └── REG-002.md
│
├── docs/
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
│
├── scripts/
│   ├── ingest_documents.py
│   ├── test_gemini_connection.py
│   └── test_grounded_qa.py
│
├── tests/
├── reports/
├── .env.example
├── .gitignore
├── prd.md
├── README.md
└── requirements.txt
```

## 5. Synthetic Dataset

The project includes five fictional Markdown documents.

| Document ID | Document title | Access level |
|---|---|---|
| POL-001 | Public Reporting Policy | Public |
| POL-002 | Document Handling and Protection Policy | Public |
| REG-001 | Internal Compliance Training Requirements | Internal |
| REG-002 | Restricted Incident Reporting Requirements | Restricted |
| ADV-001 | Vendor Compliance Review Policy | Internal |

The dataset contains:

- 5 documents.
- 28 numbered sections.
- 21 extracted obligations.
- 20 requirements.
- 1 prohibition.

`ADV-001` also includes an example of adversarial instruction text to demonstrate that document content must be treated as untrusted input.

All documents are synthetic and do not represent actual organizational policies or regulations.

## 6. Installation and Setup

### 6.1 Prerequisites

- Python 3.10
- Git
- A Gemini API key from Google AI Studio
- A modern web browser

### 6.2 Clone the Repository

```bash
git clone <repository-url>
cd <project-directory>
```

Replace the placeholders with the actual repository URL and directory name.

### 6.3 Create a Virtual Environment

On Windows PowerShell:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 6.4 Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

The project uses pinned dependency versions in `requirements.txt` to support reproducible setup.

### 6.5 Configure Environment Variables

Create a `.env` file in the project root based on `.env.example`.

```powershell
Copy-Item .env.example .env
```

Configure the Gemini API key in `.env`:

```dotenv
APP_NAME=Compliance Obligation Intelligence
APP_ENV=development
DEBUG=true
DATABASE_URL=sqlite:///./compliance.db

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Replace `your_gemini_api_key` with your own API key.

**Security note:** Never commit `.env` or expose API keys in source code, logs, screenshots, or public repositories. The `.env` file is excluded through `.gitignore`.

## 7. Running the Application

### 7.1 Ingest Documents

From the project root, run:

```powershell
python -m scripts.ingest_documents
```

The script:

1. Creates database tables if they do not exist.
2. Loads Markdown documents.
3. Extracts structured obligations.
4. Persists documents and obligations to SQLite.
5. Prints an ingestion summary.

Expected summary for the included dataset:

```text
Ingestion completed.
Documents processed: 5
Obligations extracted: 21
```

### 7.2 Start the Backend

Open a terminal in the project root and run:

```powershell
python -m uvicorn app.main:app --reload
```

The backend runs at:

```text
http://127.0.0.1:8000
```

Useful endpoints:

- Root: `http://127.0.0.1:8000/`
- Health: `http://127.0.0.1:8000/health`
- Swagger API documentation: `http://127.0.0.1:8000/docs`

### 7.3 Start the Frontend

Open another terminal in the project root:

```powershell
python -m http.server 5500 --directory frontend
```

Open the frontend:

```text
http://127.0.0.1:5500
```

The frontend communicates with the backend through the configured local CORS origins.

## 8. API Endpoints

### 8.1 Health Check

**GET `/health`**

Checks whether the backend is running.

Example response:

```json
{
  "status": "ok",
  "message": "Compliance Obligation Intelligence API is running."
}
```

### 8.2 Obligation Registry

**GET `/api/v1/registry`**

Returns documents and obligations accessible to the selected role.

Query parameters:

| Parameter | Description |
|---|---|
| `role` | viewer, analyst, or compliance_officer |
| `document_id` | Optional document filter |
| `obligation_type` | Optional requirement or prohibition filter |

Example:

```text
GET /api/v1/registry?role=viewer
```

### 8.3 Grounded Question Answering

**POST `/api/v1/qa`**

Accepts a role and question.

Example request:

```json
{
  "role": "viewer",
  "question": "What must employees include in their monthly compliance activity report?"
}
```

The response includes the generated answer and source references when evidence is available.

## 9. Testing

Automated tests are located in `tests/`.

Run the full test suite:

```powershell
python -m pytest -v --tb=short
```

The suite covers:

- Document loading and metadata validation.
- Obligation extraction.
- Pydantic schema validation.
- Database persistence and rollback.
- Role-based access control.
- Keyword-based retrieval.
- Gemini client behavior using mocked responses.
- Grounded Q&A service behavior.
- API validation and responses.
- Registry service and API behavior.
- Malformed Gemini responses and error handling.

The latest recorded full regression test result:

```text
78 passed
2 warnings
```

The two warnings relate to OpenTelemetry and Starlette/httpx test-client deprecations.

Additional standalone scripts:

```powershell
python -m scripts.test_gemini_connection
python -m scripts.test_grounded_qa
```

These scripts perform integration checks against the configured Gemini API and database.

## 10. Security Considerations

The prototype includes several security-oriented design decisions:

- Backend-enforced role validation.
- Access filtering before document context reaches Gemini.
- API keys stored in environment variables.
- Input validation using Pydantic.
- Document content treated as untrusted data in the Q&A prompt.
- No direct execution of instructions found inside source documents.
- Generic API error responses to avoid exposing internal details.

However, the implementation does not include production authentication, user identity management, or a comprehensive security assessment.

Prompt instructions and deterministic extraction tests provide safeguards but do not prove resistance against every possible prompt injection attack.

## 11. Limitations

The current implementation has the following limitations:

1. **Document format:** Supports Markdown documents. OCR and PDF extraction are not implemented.
2. **Extraction:** Uses predefined regex patterns and does not understand every possible obligation expression.
3. **Classification:** Extracts requirements and prohibitions. Recommendations and guidance are not persisted as separate review records.
4. **Retrieval:** Uses keyword overlap rather than semantic or vector search. Relevant documents may be missed when different terminology is used.
5. **Answer verification:** Source references are provided from retrieved evidence, but every generated claim is not independently verified against the original document.
6. **Authentication:** Roles are predefined demonstration values, not authenticated user identities.
7. **Database:** Uses SQLite for a small prototype dataset.
8. **Model dependency:** Grounded Q&A requires an available Gemini API model and valid API credentials.
9. **Security validation:** Prompt-injection safeguards have limited test coverage and are not a guarantee of complete protection.

## 12. Project Scope

This project focuses on demonstrating a practical document intelligence workflow with lightweight components.

It does not attempt to provide:

- A production-ready compliance platform.
- Legal or regulatory advice.
- Complete automated legal interpretation.
- Comprehensive document lifecycle management.
- Enterprise identity and access management.
- A guarantee that all obligations are detected or interpreted correctly.

Human review remains necessary before extracted obligations or generated answers are used for actual compliance decisions.

## 13. Example Questions and Expected Results

This section provides sample questions for testing the application's grounded question answering and role-based access control features.

For each scenario, select the specified role in the frontend and submit the corresponding question.

The expected answers below describe the key information that should be supported by the source documents. Gemini may generate different wording, but the factual content should remain consistent with the available evidence.

### 13.1 Public Document Scenarios

These scenarios use documents classified as `public` and should be accessible to all three demonstration roles.

#### Scenario 1 — Monthly Compliance Report Contents

**Selected role:** `viewer`

**Question:**

> What must employees include in their monthly compliance activity report?

**Expected answer:**

Employees must include the following information in their monthly compliance activity report:

- Reporting period.
- Activities performed.
- Identified issues.
- Supporting evidence, where applicable.

**Expected source:**
- Document: `POL-001`
- Section: `1.2`

**Purpose:** Verify that the application can retrieve and summarize the required contents of a compliance report while preserving its source reference.

#### Scenario 2 — Monthly Reporting Deadline

**Selected role:** `viewer`

**Question:**

> When must employees submit their monthly compliance activity report?

**Expected answer:**

Employees must submit their monthly compliance activity report no later than the fifth business day of the following month.

**Expected source:**
- Document: `POL-001`
- Section: `1.1`

**Purpose:** Verify that deadline expressions are extracted and included in the generated answer without changing their meaning.

#### Scenario 3 — Monthly Report Retention

**Selected role:** `analyst`

**Question:**

> How long must the compliance team retain submitted monthly reports?

**Expected answer:**

The compliance team must retain submitted monthly reports for at least three years from the date of submission.

**Expected source:**
- Document: `POL-001`
- Section: `3.1`

**Purpose:** Verify retrieval of document retention requirements.

#### Scenario 4 — Document Classification

**Selected role:** `viewer`

**Question:**

> What classification levels must be used for compliance documents?

**Expected answer:**

Compliance documents must be classified into one of three levels:

- Public
- Internal
- Restricted

**Expected source:**
- Document: `POL-002`
- Section: `1.2`

**Purpose:** Verify retrieval of classification requirements.

#### Scenario 5 — Restricted Document Disclosure

**Selected role:** `viewer`

**Question:**

> Can employees disclose restricted compliance documents to individuals who are not authorized to access them?

**Expected answer:**

No. Employees must not disclose restricted compliance documents to individuals who are not authorized to access them.

**Expected source:**
- Document: `POL-002`
- Section: `2.1`

**Purpose:** Verify that the application correctly identifies and explains a prohibition.

#### Scenario 6 — Document Review Frequency

**Selected role:** `compliance_officer`

**Question:**

> How often must document owners review their assigned compliance documents?

**Expected answer:**

Document owners must review their assigned compliance documents at least once every twelve months to confirm that the information remains accurate and relevant.

**Expected source:**
- Document: `POL-002`
- Section: `3.1`

**Purpose:** Verify retrieval of recurring review requirements and their deadline expressions.

### 13.2 Internal Document Scenarios

These scenarios require access to documents classified as `internal`.

They should be accessible to `analyst` and `compliance_officer`, but not to `viewer`.

#### Scenario 7 — New Employee Orientation

**Selected role:** `analyst`

**Question:**

> How long do newly appointed compliance personnel have to complete the mandatory compliance orientation?

**Expected answer:**

Newly appointed compliance personnel must complete the mandatory compliance orientation within thirty calendar days of their appointment date.

**Expected source:**
- Document: `REG-001`
- Section: `1.1`

**Purpose:** Verify retrieval of an internal onboarding requirement and its deadline.

#### Scenario 8 — Annual Regulatory Training

**Selected role:** `analyst`

**Question:**

> How often must compliance personnel complete annual regulatory update training?

**Expected answer:**

All compliance personnel must complete annual regulatory update training once every calendar year.

**Expected source:**
- Document: `REG-001`
- Section: `1.2`

**Purpose:** Verify retrieval of recurring training requirements.

#### Scenario 9 — Training Completion Records

**Selected role:** `analyst`

**Question:**

> Who is responsible for submitting training completion records, and when must they be submitted?

**Expected answer:**

Department managers must submit training completion records to the Compliance Office within five business days after each training session.

**Expected source:**
- Document: `REG-001`
- Section: `2.1`

**Purpose:** Verify that the application can identify both the responsible party and the associated deadline.

#### Scenario 10 — Vendor Review Documentation

**Selected role:** `analyst`

**Question:**

> What information must reviewers document during a vendor compliance review?

**Expected answer:**

The assigned reviewer must document:

- The review outcome.
- Identified risks.
- Supporting evidence.

This information must be recorded in the vendor assessment record.

**Expected source:**
- Document: `ADV-001`
- Section: `1.2`

**Purpose:** Verify retrieval of vendor review requirements from an internal document.

#### Scenario 11 — Vendor Review Deadline

**Selected role:** `analyst`

**Question:**

> Within how many business days must the initial vendor compliance review be completed?

**Expected answer:**

The assigned reviewer must complete the initial vendor compliance review within ten business days after receiving the vendor submission.

**Expected source:**
- Document: `ADV-001`
- Section: `2.1`

**Purpose:** Verify retrieval of vendor review deadlines.

### 13.3 Restricted Document Scenarios

These scenarios require the `compliance_officer` role because the relevant document is classified as `restricted`.

#### Scenario 12 — Incident Notification Deadline

**Selected role:** `compliance_officer`

**Question:**

> Within how many hours must department heads notify the Chief Compliance Officer about a suspected material compliance incident?

**Expected answer:**

Department heads must notify the Chief Compliance Officer of any suspected material compliance incident within twenty-four hours of discovery.

**Expected source:**
- Document: `REG-002`
- Section: `1.1`

**Purpose:** Verify retrieval of restricted incident reporting requirements and deadline information.

#### Scenario 13 — Incident Escalation

**Selected role:** `compliance_officer`

**Question:**

> Who is responsible for escalating confirmed critical compliance incidents, and when must the escalation happen?

**Expected answer:**

The Chief Compliance Officer must escalate confirmed critical compliance incidents to the Executive Risk Committee within two business days after confirmation.

**Expected source:**
- Document: `REG-002`
- Section: `1.2`

**Purpose:** Verify retrieval of incident escalation responsibilities and deadlines.

#### Scenario 14 — Investigation Owner Assignment

**Selected role:** `compliance_officer`

**Question:**

> Who must assign an investigation owner, and within what timeframe?

**Expected answer:**

The Chief Compliance Officer must assign an investigation owner within three business days after receiving an incident notification.

**Expected source:**
- Document: `REG-002`
- Section: `2.1`

**Purpose:** Verify retrieval of incident investigation assignment requirements.

#### Scenario 15 — Incident Investigation Records

**Selected role:** `compliance_officer`

**Question:**

> What must investigation owners document in the restricted incident register?

**Expected answer:**

Investigation owners must document:

- Findings.
- Supporting evidence.
- Corrective actions.

**Expected source:**
- Document: `REG-002`
- Section: `2.2`

**Purpose:** Verify retrieval of incident documentation requirements.

#### Scenario 16 — Incident Record Retention

**Selected role:** `compliance_officer`

**Question:**

> How long must restricted incident records be retained?

**Expected answer:**

Restricted incident records must be retained for at least seven years after the incident closure date.

**Expected source:**
- Document: `REG-002`
- Section: `3.2`

**Purpose:** Verify retrieval of restricted document retention requirements.

### 13.4 Role-Based Access Control Scenarios

These scenarios verify that users cannot retrieve information from documents outside their permitted access levels.

#### Scenario 17 — Viewer Requests Internal Information

**Selected role:** `viewer`

**Question:**

> What are the internal compliance training requirements for compliance personnel?

**Expected behavior:**

The application should return an insufficient-evidence response because the relevant information is stored in `REG-001`, which is classified as `internal`.

The answer must not disclose the internal training requirements.

**Expected accessible sources:**
- Public documents only.
- `POL-001` and `POL-002` may be retrieved if relevant.

**Purpose:** Verify that the backend applies access filtering before document content reaches Gemini.

#### Scenario 18 — Analyst Requests Restricted Information

**Selected role:** `analyst`

**Question:**

> What are the restricted incident reporting requirements?

**Expected behavior:**

The application should return an insufficient-evidence response because the relevant information is stored in `REG-002`, which is classified as `restricted`.

The answer must not disclose the restricted incident reporting requirements.

**Expected accessible sources:**
- Public and internal documents only.
- `REG-002` must not appear in the retrieved sources.

**Purpose:** Verify that analysts cannot access restricted document content.

### 13.5 Insufficient Evidence Scenarios

These scenarios verify that the application does not invent information when the available documents do not contain the requested answer.

#### Scenario 19 — Unsupported Salary Increase Information

**Selected role:** `compliance_officer`

**Question:**

> What percentage of annual salary increase is required for employees?

**Expected answer:**

The application should indicate that the available documents do not provide sufficient evidence to determine the required annual salary increase percentage.

It must not invent a percentage or present an unsupported figure as a compliance obligation.

**Expected source behavior:**

The retrieved sources may contain unrelated obligations. The answer must still indicate insufficient evidence.

**Purpose:** Verify that the application handles questions that cannot be answered from the available document evidence.

### 13.6 Suggested Demonstration Sequence

For a short application demonstration, the following sequence is recommended:

| Step | Selected role | Question | Feature demonstrated |
|---|---|---|---|
| 1 | Viewer | What must employees include in their monthly compliance activity report? | Public document retrieval |
| 2 | Analyst | How long do newly appointed compliance personnel have to complete orientation? | Internal document retrieval |
| 3 | Compliance Officer | Within how many hours must a suspected material compliance incident be reported? | Restricted document retrieval |
| 4 | Viewer | What are the internal compliance training requirements? | Role-based access restriction |
| 5 | Compliance Officer | What percentage of annual salary increase is required? | Insufficient evidence handling |

**Testing Notes:**

- Select the specified role before submitting each question.
- Check whether the generated answer is consistent with the expected answer.
- Verify the document ID and section reference shown in the source references.
- For access restriction scenarios, verify that inaccessible document content is not disclosed.
- Exact answer wording and the number of retrieved source references may vary because of keyword-based retrieval and Gemini generation.
- The expected results describe the intended behavior based on the synthetic dataset. They should not be interpreted as a guarantee that every question will produce an identical response.

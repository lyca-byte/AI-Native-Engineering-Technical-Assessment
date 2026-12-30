# OpsFlow AI
## Agentic Workforce Automation

OpsFlow AI is an agentic workforce automation system designed to automate internal business operations through natural language request processing, AI-assisted classification, deterministic policy evaluation, multi-level approval workflows, and controlled execution.

The system allows employees to submit operational requests using natural language. An AI model interprets the request and extracts relevant information, while deterministic Python services validate the extracted data, evaluate business policies, determine the required approvers, and control execution.

The project focuses on combining AI capabilities with predictable, auditable, and controlled business processes. The AI model does not have authority to approve or execute consequential actions. All business rules, approval decisions, authorization checks, state transitions, and execution controls are handled by the backend.

---

## 1. Project Overview

### 1.1 Business Problem

Internal business operations often involve repetitive administrative workflows, including:

- Invoice payment requests.
- Employee system access requests.
- Employee leave requests.
- Equipment procurement requests.

These processes may require employees to submit requests, administrators to validate information, managers or finance personnel to approve requests, and operational teams to execute approved actions.

When these activities are handled manually, organizations may experience:

- Repetitive administrative work.
- Inconsistent request formats.
- Incomplete request information.
- Delays in approval processes.
- Difficulty tracking request status.
- Limited visibility into execution results.
- Inconsistent enforcement of approval policies.
- Difficulty maintaining an auditable history of decisions and actions.

OpsFlow AI addresses these problems by providing a centralized workflow that accepts natural language requests and processes them through a controlled automation pipeline.

### 1.2 Project Objectives

The main objectives are:

1. Provide a centralized interface for submitting and monitoring internal operational requests.
2. Use an AI model to classify incoming requests and extract structured information.
3. Validate extracted information before processing requests further.
4. Apply deterministic business policies to determine approval requirements.
5. Support multiple approval levels when required.
6. Execute approved requests through mock external integrations.
7. Implement idempotency to prevent duplicate execution.
8. Handle execution failures and uncertain external outcomes safely.
9. Maintain audit logs for important workflow events.
10. Provide an operational dashboard and request detail interface.

### 1.3 Core Design Principle

OpsFlow AI follows the principle:

**AI interprets; deterministic backend logic decides and executes.**

The AI model is responsible for understanding natural language and producing structured classification results. It is not responsible for determining whether a request is authorized, whether an approval is valid, or whether an external action should be executed.

The backend remains responsible for:

- Input validation.
- Business policy evaluation.
- Approval routing.
- Approver role verification.
- Approval state management.
- Execution authorization.
- Idempotency.
- Execution result handling.
- Audit logging.
- Request state transitions.

This separation reduces the risk of an AI-generated response directly triggering unauthorized business operations.

---

## 2. Main Features

### 2.1 Natural Language Request Submission

Employees can submit requests using natural language through the web interface.

Supported request categories:

- Invoice Payment.
- System Access.
- Leave Request.
- Equipment Request.

The request description is processed by the backend and sent to the AI classification service.

### 2.2 AI Classification and Information Extraction

The system uses Google Gemini through the Google GenAI SDK.

The AI classification service identifies the request category and extracts relevant information into a structured format.

The extracted information is validated using Pydantic schemas and deterministic validation services.

The AI model is not trusted to enforce business rules or authorization policies.

Request descriptions are treated as untrusted input. Instructions embedded in a request description cannot override the system's business rules or execution controls.

### 2.3 Request Validation

The validation service checks whether the extracted information satisfies the requirements of the identified request category.

Requests with missing or invalid information are not forwarded directly to approval.

Depending on the validation result, a request may enter the Needs Clarification state.

### 2.4 Deterministic Policy Routing

The policy service determines the required approver roles based on request category and applicable business rules.

Approval requirements are evaluated by Python code rather than by the AI model.

### 2.5 Multi-Level Approval

The approval service supports multiple required approver roles.

All required approvers must approve a request before execution is allowed.

The system also checks:

- Whether the request is in an eligible state.
- Whether the employee submitting approval is active.
- Whether the approver has the required role.
- Whether self-approval is being attempted.
- Whether the same employee or role has already submitted an approval.

Approval operations are performed transactionally.

### 2.6 Controlled Request Execution

Approved requests can be executed through mock integration services.

Supported mock operations:

- ERP invoice payment.
- IT system access.
- HR leave request.
- Procurement equipment request.

The mock integration layer simulates external operations without connecting to real enterprise systems.

### 2.7 Idempotent Execution

The execution service generates a stable idempotency key for each request action.

The key is used to prevent duplicate side effects when an execution request is repeated.

The execution service distinguishes between:

- Pending execution.
- Successful execution.
- Failed execution.
- Unknown execution outcome.

A successful execution replay returns the previously stored result instead of performing the external operation again.

### 2.8 Failure and Reconciliation Handling

The system distinguishes between known execution failures and uncertain execution outcomes.

Known failures are recorded as failed executions.

Timeouts and unexpected outcomes are treated as unknown because the system cannot safely determine whether the external operation was completed.

Unknown executions are moved to Reconciliation Required.

The system does not automatically retry unknown executions.

### 2.9 Audit Logging

Important workflow events are recorded in the audit log.

Audit history can be retrieved through the API and displayed on the request detail page.

The audit history provides visibility into request processing, approvals, and execution outcomes.

### 2.10 Operational Dashboard

The frontend provides:

- System health information.
- Request statistics.
- Request category summaries.
- Recent requests.
- Request status information.
- Search and status filtering.
- Pagination.
- Request submission.
- Request detail views.
- Approval actions.
- Execution actions.
- Audit history.

---

## 3. Technology Stack

### 3.1 Backend

| Technology | Purpose |
|---|---|
| Python 3.10.0 | Main programming language |
| FastAPI 0.162.5 | REST API framework |
| Uvicorn 0.54.0 | ASGI application server |
| Pydantic 2.14.4 | Data validation and schemas |
| Google GenAI 2.33.0 | Gemini model integration |
| python-dotenv 1.2.5 | Environment variable loading |
| SQLite | Relational database |
| Python standard library | Database access, JSON handling, UUID generation, timestamps, and other utilities |

### 3.2 Frontend

| Technology | Purpose |
|---|---|
| HTML5 | Page structure |
| CSS3 | Styling and responsive layout |
| Vanilla JavaScript | Frontend logic and API communication |
| Fetch API | HTTP requests to the backend |

The frontend uses vanilla HTML, CSS, and JavaScript without a frontend framework.

### 3.3 Testing

| Technology | Version / Purpose |
|---|---|
| pytest | 8.4.2 |
| pluggy | 1.6.0 |
| httpx | 0.29.0 |
| FastAPI TestClient | API testing |
| SQLite | Test database operations |

### 3.4 Development Environment

- Operating System: Windows.
- Python Version: 3.10.0.
- Virtual Environment: `.venv`.
- Database: SQLite.
- Local Backend: `http://127.0.0.1:8000`.
- Local Frontend: `http://127.0.0.1:5500`.

---

## 4. System Architecture

OpsFlow AI uses a layered architecture to separate the frontend, API layer, business services, AI classification, database operations, and external integration simulations.

### 4.1 High-Level Architecture

```mermaid
flowchart TD
    A[Employee] --> B[Web Frontend]
    B --> C[FastAPI Backend]

    C --> D[Request API]
    C --> E[Approval API]
    C --> F[Execution API]
    C --> G[Query and Audit API]

    D --> H[Request Service]
    H --> I[Classification Service]
    I --> J[Google Gemini]

    H --> K[Validation Service]
    K --> L[Policy Service]

    L --> M[Approval Service]
    M --> N[(SQLite Database)]

    E --> M

    F --> O[Execution Service]
    O --> P[Mock Integration Layer]

    P --> Q[Mock ERP]
    P --> R[Mock IT]
    P --> S[Mock HR]
    P --> T[Mock Procurement]

    O --> N
    G --> N
```

### 4.2 Architectural Responsibilities

**Frontend Layer**

Responsible for displaying operational information, collecting employee requests, submitting approval decisions, triggering execution, and displaying request history.

**API Layer**

Responsible for exposing HTTP endpoints, validating API input, invoking application services, and returning structured responses.

**Service Layer**

Responsible for business operations such as request processing, validation, policy evaluation, approval management, execution management, and audit retrieval.

**AI Classification Layer**

Responsible for interpreting natural language requests and extracting structured information.

**Database Layer**

Responsible for storing employees, requests, approvals, executions, audit records, and persistent mock ERP payment records.

**Integration Layer**

Responsible for simulating interactions with external enterprise systems.

---

## 5. Request Processing Workflow

### 5.1 Main Workflow

```mermaid
flowchart TD
    A[Employee submits request] --> B[Create request record]
    B --> C[AI classification]
    C --> D[Extract structured information]
    D --> E[Validate extracted information]

    E -->|Invalid or incomplete| F[Needs Clarification]
    E -->|Valid| G[Evaluate business policy]

    G --> H[Determine required approvers]
    H --> I[Pending Approval]

    I --> J[Approver submits decision]

    J -->|Rejected| K[Rejected]
    J -->|All approvals complete| L[Approved]

    L --> M[Execution Service]
    M --> N[Check approvals and idempotency]

    N -->|Allowed| O[Execute mock integration]

    O -->|Success| P[Completed]
    O -->|Known failure| Q[Failed]
    O -->|Unknown outcome| R[Reconciliation Required]
```

### 5.2 Request Lifecycle

The request lifecycle includes the following statuses:

| Status | Description |
|---|---|
| Submitted | The request has been submitted. |
| Processing | The backend is processing and classifying the request. |
| Needs Clarification | Required information is missing or invalid. |
| Pending Approval | The request is waiting for required approvals. |
| Rejected | An approver rejected the request. |
| Approved | All required approvals have been completed. |
| Executing | The system is processing the execution operation. |
| Completed | The execution completed successfully. |
| Failed | The execution failed with a known outcome. |
| Cancelled | The request has been cancelled. |
| Reconciliation Required | The execution outcome is uncertain and requires further investigation. |

Not every status is necessarily reachable through the current frontend. The statuses represent the workflow state model implemented across the backend services.

### 5.3 Execution Status

Execution records use a separate status field:

| Execution Status | Description |
|---|---|
| pending | Execution has been claimed and is in progress. |
| succeeded | The integration operation completed successfully. |
| failed | The integration operation failed with a known outcome. |
| unknown | The operation outcome cannot be determined safely. |

Separating request status from execution status allows the system to track the business workflow and the technical execution outcome independently.

---

## 6. Business Policies

### 6.1 Approval Threshold

The system uses an approval threshold of IDR 10,000,000.

The approval rules are deterministic and implemented in the policy service.

### 6.2 Approval Matrix

| Request Category | Condition | Required Approver |
|---|---|---|
| Invoice Payment | Amount <= IDR 10,000,000 | Manager |
| Invoice Payment | Amount > IDR 10,000,000 | Finance Approver |
| System Access | All requests | IT Admin |
| Leave Request | All requests | Manager |
| Equipment Request | Amount <= IDR 10,000,000 | Manager |
| Equipment Request | Amount > IDR 10,000,000 | Manager and Finance Approver |

For requests requiring multiple approver roles, all required approvals must be completed before execution.

### 6.3 Synthetic Employee Directory

The project uses a synthetic employee dataset for demonstration and testing.

| Employee ID | Employee Name | Role |
|---|---|---|
| EMP001 | Andi Pratama | Staff |
| EMP002 | Budi Santoso | Staff |
| EMP003 | Citra Lestari | Staff |
| EMP004 | Dimas Saputra | Staff |
| EMP005 | Eka Putri | Staff |
| EMP006 | Farhan Akbar | Manager |
| EMP007 | Gita Maharani | Finance Approver |
| EMP008 | Hendra Wijaya | IT Admin |
| EMP009 | Manager Kedua | Manager, testing only |

The employee directory is stored in SQLite.

Employee IDs are used to simulate actors in the workflow. They are not a substitute for production authentication.

---

## 7. Supported Request Categories

### 7.1 Invoice Payment

Used to request payment for an invoice.

The workflow includes:

1. Natural language request submission.
2. Invoice information extraction.
3. Request validation.
4. Approval routing based on invoice amount.
5. Required approval.
6. Mock ERP payment execution.
7. Execution result recording.

The mock ERP integration stores successful payment records in SQLite.

### 7.2 System Access

Used to request access to an internal system.

The workflow includes:

1. Request submission.
2. System access information extraction.
3. Validation.
4. IT Admin approval.
5. Mock IT operation execution.
6. Execution result recording.

### 7.3 Leave Request

Used to request employee leave.

The workflow includes:

1. Request submission.
2. Leave information extraction.
3. Validation.
4. Manager approval.
5. Mock HR operation execution.
6. Execution result recording.

### 7.4 Equipment Request

Used to request equipment for business operations.

The workflow includes:

1. Request submission.
2. Equipment information extraction.
3. Estimated cost validation.
4. Approval routing based on estimated cost.
5. Required approval.
6. Mock procurement operation execution.
7. Execution result recording.

---

## 8. AI Classification and Data Validation

### 8.1 Gemini Integration

The classification service uses Google Gemini through the Google GenAI SDK.

The implementation uses:

- `client.interactions.create`
- Model: `gemini-3.5-flash-lite`
- JSON schema-based structured output.
- `thinking_level=minimal`.
- `store=False`.

The classification service parses the model output and validates it using Pydantic.

### 8.2 Classification Responsibilities

The AI model is responsible for:

- Identifying the request category.
- Extracting relevant request information.
- Returning structured classification data.

The AI model is not responsible for:

- Approving requests.
- Determining employee authorization.
- Changing business policies.
- Executing integrations.
- Bypassing required approval steps.

### 8.3 Validation Responsibilities

The validation service checks extracted information before the request is routed to approval.

Validation is performed by deterministic Python code.

The policy service also validates monetary amounts used for approval routing through `parse_idr_amount()`.

The monetary parser supports integer amounts and consistently formatted thousands separators using commas, dots, or spaces. Decimal suffix formats are not established as supported.

---

## 9. Approval and Execution Safety

### 9.1 Approval Validation

The approval service checks that:

- The request exists.
- The request is in the correct state.
- The approver is an active employee.
- The approver has the required role.
- The approver is not the request submitter.
- The same employee or role has not already submitted an approval.

Approval updates use SQLite transactions with `BEGIN IMMEDIATE` to protect the approval operation from conflicting concurrent changes.

### 9.2 Execution Authorization

The execution service verifies required approvals before starting a new execution or retrying a failed execution.

A request cannot be executed merely because the frontend displays an approval action or because an AI model classified the request as valid.

The backend performs the actual authorization checks.

### 9.3 Idempotency

The execution service generates a deterministic idempotency key using UUID5 based on the request identifier and action type.

This key is reused for retries of the same operation.

The execution service checks existing execution records before performing an integration call.

The main execution behavior is:

- A previously successful execution returns the stored result.
- A pending execution blocks another execution attempt.
- An unknown execution requires reconciliation.
- A failed execution can be retried when the request state and required approvals permit it.
- A new execution is allowed only when the request is approved and all required approvals are present.

Successful execution replay does not create another external side effect.

### 9.4 Unknown Execution Outcomes

An external integration may time out after an operation has already been performed.

In such cases, blindly retrying could create duplicate side effects.

OpsFlow AI therefore records uncertain outcomes as `unknown` and moves the request to Reconciliation Required.

There is currently no automatic reconciliation resolution endpoint.

A pending execution left behind by a process crash can also block further execution attempts and requires manual investigation.

---

## 10. Mock Integration Layer

The project uses mock integrations to demonstrate the execution architecture without connecting to real enterprise systems.

### 10.1 Mock ERP

The mock ERP integration simulates invoice payment processing.

Supported behavior:

- Validate payment information.
- Check for an existing payment.
- Record successful payment results.
- Prevent duplicate payment records using request and idempotency constraints.
- Simulate successful execution.
- Simulate known failure.
- Simulate timeout after persistence.

The mock ERP payment state is stored persistently in SQLite.

The database uses unique constraints to provide additional protection against duplicate payment records.

### 10.2 Mock IT, HR, and Procurement

The mock operations integration simulates:

- System access operations.
- Leave request operations.
- Equipment procurement operations.

The integration layer validates required fields and supports success, failure, and timeout modes.

Successful mock operations generate external reference identifiers.

These operations do not persist their external side effects in a separate durable external-system database.

### 10.3 Mock Integration Modes

The environment variable `MOCK_INTEGRATION_MODE` controls the simulated integration behavior.

| Mode | Behavior |
|---|---|
| success | Simulates successful execution. |
| failure | Simulates a known integration failure. |
| timeout | Simulates an uncertain execution outcome. |

These modes are intended for development and testing.

They do not represent real ERP, IT, HR, or procurement integrations.

---

## 11. Database Design

OpsFlow AI uses SQLite for persistent application data.

The database file is:

`data/opsflow.db`

### 11.1 Database Tables

The database initialization process creates the following six tables:

1. `employees`
2. `requests`
3. `approvals`
4. `executions`
5. `audit_logs`
6. `mock_erp_payments`

### 11.2 Employees

Stores synthetic employee information, including employee identifiers, names, roles, active status, and timestamps.

### 11.3 Requests

Stores submitted operational requests and their processing information.

Request records contain information used by the classification, validation, approval, and execution workflows.

The database includes a `document_ref` column, but the current request schema, service, and frontend do not implement the supporting document reference workflow.

### 11.4 Approvals

Stores approval decisions and related approval information.

The approval service uses the table to determine whether all required approver roles have completed their decisions.

### 11.5 Executions

Stores execution records, including action type, idempotency key, status, attempt count, and integration response information.

### 11.6 Audit Logs

Stores workflow events and related metadata.

Audit history can be retrieved chronologically.

### 11.7 Mock ERP Payments

Stores successful mock ERP payment records.

The table includes:

- `payment_id`
- `request_id`
- `invoice_number`
- `vendor`
- `amount`
- `currency`
- `idempotency_key`
- `status`
- `created_at`

The table uses unique constraints and an invoice index to support payment lookup and duplicate prevention.

---

## 12. Project Structure

```text
OpsFlow AI/
│
├── app/
│   ├── api/
│   │   └── routes/
│   │       ├── requests.py
│   │       ├── approvals.py
│   │       └── executions.py
│   │
│   ├── db/
│   │   └── database.py
│   │
│   ├── integrations/
│   │   ├── mock_erp.py
│   │   └── mock_operations.py
│   │
│   ├── schemas/
│   │   ├── request.py
│   │   ├── classification.py
│   │   ├── validation.py
│   │   └── approval.py
│   │
│   ├── services/
│   │   ├── classification_service.py
│   │   ├── validation_service.py
│   │   ├── employee_service.py
│   │   ├── request_service.py
│   │   ├── policy_service.py
│   │   ├── approval_service.py
│   │   ├── execution_service.py
│   │   ├── audit_service.py
│   │   └── request_query_service.py
│   │
│   └── main.py
│
├── data/
│   └── opsflow.db
│
├── frontend/
│   ├── index.html
│   ├── assets/
│   │   ├── css/
│   │   │   └── style.css
│   │   │
│   │   └── js/
│   │       ├── api.js
│   │       ├── dashboard.js
│   │       ├── requests.js
│   │       ├── app.js
│   │       ├── submit-request.js
│   │       └── request-detail.js
│   │
│   └── pages/
│       ├── submit-request.html
│       └── request-detail.html
│
├── scripts/
│   ├── init_db.py
│   └── seed_employees.py
│
├── tests/
│   ├── test_request_service.py
│   ├── test_request_api.py
│   ├── test_policy_service.py
│   ├── test_approval_service.py
│   ├── test_approval_api.py
│   ├── test_execution_service.py
│   ├── test_mock_erp.py
│   ├── test_mock_operations.py
│   └── other test modules
│
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

The structure above summarizes the main implemented components. Additional test modules and supporting files may exist in the working repository.

---

## 13. Installation and Setup

### 13.1 Prerequisites

Make sure the following tools are installed:

- Python 3.10.
- pip.
- Git.
- A modern web browser.
- A Google Gemini API key.

### 13.2 Clone the Repository

```bash
git clone <repository-url>
cd <project-directory>
```

Replace the repository URL and project directory with the actual repository information.

### 13.3 Create a Virtual Environment

Windows PowerShell:

```powershell
python -m venv .venv
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 13.4 Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

The project uses Python 3.10.0 and pytest 8.4.2 for the verified test environment.

### 13.5 Configure Environment Variables

Create a `.env` file in the project root.

```env
APP_NAME=OpsFlow AI
APP_ENV=development
DEBUG=True

GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite

DATABASE_URL=sqlite:///./data/opsflow.db

MOCK_INTEGRATION_MODE=success

FRONTEND_URL=http://127.0.0.1:5500
```

Set `GEMINI_API_KEY` to a valid Google Gemini API key.

Do not commit the `.env` file or expose API keys in source code, screenshots, or public repositories.

The `.env.example` file provides the configuration template without storing the actual API key.

---

## 14. Database Initialization

Initialize the database:

```powershell
python -m scripts.init_db
```

Seed the synthetic employee directory:

```powershell
python -m scripts.seed_employees
```

The employee seeding process uses an upsert strategy based on employee ID.

Running the seed script again updates the existing employee records instead of inserting duplicate employee identifiers.

The database initialization process creates the application tables and supporting indexes.

---

## 15. Running the Application

### 15.1 Start the Backend

Activate the virtual environment and run:

```powershell
uvicorn app.main:app --reload
```

The backend runs at:

`http://127.0.0.1:8000`

FastAPI interactive documentation:

`http://127.0.0.1:8000/docs`

Health endpoint:

`http://127.0.0.1:8000/health`

### 15.2 Start the Frontend

Open another terminal and navigate to the frontend directory.

Run the frontend using a local static server, for example:

```powershell
cd frontend
python -m http.server 5500
```

Open:

`http://127.0.0.1:5500`

The frontend communicates with the FastAPI backend through the configured API base URL.

### 15.3 CORS Configuration

The backend uses FastAPI CORS middleware.

The configured frontend origin is controlled by `FRONTEND_URL`.

The verified configuration allows:

`http://127.0.0.1:5500`

A request from:

`http://127.0.0.1:3000`

was rejected by the tested CORS configuration.

---

## 16. API Endpoints

The backend exposes the following main endpoints.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Check backend health. |
| POST | `/api/v1/requests` | Submit a new operational request. |
| GET | `/api/v1/requests/{request_id}` | Retrieve request details. |
| POST | `/api/v1/requests/{request_id}/approvals` | Submit an approval decision. |
| GET | `/api/v1/requests/{request_id}/execution` | Retrieve execution details. |
| POST | `/api/v1/requests/{request_id}/execute` | Execute an approved request. |
| GET | `/api/v1/requests/{request_id}/audit` | Retrieve request audit history. |

The API is versioned using the `/api/v1` prefix.

### 16.1 Health Check

```http
GET /health
```

Used to check whether the backend is running.

### 16.2 Submit Request

```http
POST /api/v1/requests
```

Accepts employee information and a natural language request description.

The request is processed by the request service and classification pipeline.

### 16.3 Retrieve Request Details

```http
GET /api/v1/requests/{request_id}
```

Returns request information, including available classification, extracted information, validation results, approval requirements, and current status.

### 16.4 Submit Approval

```http
POST /api/v1/requests/{request_id}/approvals
```

Submits an approver's decision and optional comment.

The approval service validates the actor and required approver role before updating the request.

### 16.5 Retrieve Execution Details

```http
GET /api/v1/requests/{request_id}/execution
```

Returns execution information, including status, attempt count, and integration response information.

### 16.6 Execute Request

```http
POST /api/v1/requests/{request_id}/execute
```

Starts execution when the request satisfies the backend execution requirements.

The execution service performs approval checks and idempotency checks before invoking the mock integration.

### 16.7 Retrieve Audit History

```http
GET /api/v1/requests/{request_id}/audit
```

Returns the chronological audit history for a request.

The audit service supports pagination through `limit` and `offset`.

The implemented limit range is 1–100.

---

## 17. Frontend Components

### 17.1 Dashboard

The dashboard provides an overview of operational requests.

Its main components include:

- System health indicator.
- Request statistics.
- Category summary.
- Recent request table.
- Request search.
- Status filtering.
- Pagination.
- Navigation to request submission and request details.

### 17.2 Submit Request Page

The submission page provides:

- Employee selection.
- Request description input.
- Character count.
- Input validation.
- Request submission.
- Submission result display.
- Navigation back to the dashboard.

The frontend generates a submission idempotency key and reuses it when retrying the same submission attempt.

### 17.3 Request Detail Page

The request detail page displays:

- Request information.
- Current status.
- Employee information.
- Request description.
- Extracted information.
- Validation results.
- Approval history.
- Approval form.
- Execution details.
- Execution action.
- Audit history.

### 17.4 Frontend API Module

The `api.js` module centralizes backend communication.

It exposes `window.OpsFlowAPI` and provides functions for:

- Building API URLs.
- Sending HTTP requests.
- Handling API responses.
- Checking system health.
- Retrieving employees.
- Retrieving requests.
- Retrieving request details.
- Submitting requests.
- Retrieving approval history.
- Submitting approvals.
- Retrieving execution details.
- Executing requests.
- Retrieving audit history.

---

## 18. Testing and Verification

Testing was performed throughout the development phases.

The project includes tests for request processing, API endpoints, policy evaluation, approval operations, execution behavior, idempotency, and mock integrations.

### 18.1 Test Coverage Areas

**Request Processing**

- Request creation.
- Classification flow.
- Validation behavior.
- Request state transitions.
- Error handling.

**Policy Evaluation**

- Request category routing.
- Monetary threshold evaluation.
- Approver role determination.
- Invalid monetary amount handling.

**Approval Workflow**

- Valid approval.
- Invalid approver role.
- Inactive employee.
- Self-approval prevention.
- Duplicate approval prevention.
- Multiple approval requirements.
- Rejection behavior.

**Execution Workflow**

- Execution authorization.
- Required approval verification.
- Idempotency key generation.
- Successful execution.
- Failed execution.
- Unknown execution outcome.
- Repeated execution handling.
- Retry behavior.

**Mock Integrations**

- Mock ERP payment validation.
- Duplicate payment prevention.
- Successful payment persistence.
- Failure simulation.
- Timeout simulation.
- Mock IT operations.
- Mock HR operations.
- Mock procurement operations.

**API and Audit**

- API request and response behavior.
- Request detail retrieval.
- Execution detail retrieval.
- Audit history retrieval.
- Audit pagination and ordering.

### 18.2 Final Test Result

The final full test suite was executed using:

```powershell
python -m pytest -v
```

Recorded result:

```text
Python 3.10.0
pytest 8.4.2
pluggy 1.6.0

collected 200 items

200 passed, 3 warnings in 15.09s
```

<mark>All 200 tests passed.</mark>

There were zero test failures.

### 18.3 Dependency Warnings

The final test run reported three deprecation warnings:

1. OpenTelemetry `_logs` import is deprecated; the warning recommends `opentelemetry.logs`.
2. Starlette TestClient integration with httpx is deprecated; the warning recommends `httpx2`.
3. `HTTP_422_UNPROCESSABLE_ENTITY` is deprecated; the warning recommends `HTTP_422_UNPROCESSABLE_CONTENT`.

These warnings did not cause test failures.

### 18.4 Testing Dependency Compatibility

An attempt to use pytest 9.2.0 resulted in an internal error involving `NodeId._str_cache`.

The test environment was stabilized by using:

- pytest 8.4.2.
- pluggy 1.6.0.

The final full test result was obtained using this compatible environment.

---

## 19. Manual End-to-End Verification

The frontend and backend were manually tested using a leave request workflow.

### 19.1 Request Submission

An incomplete leave request was submitted.

Result:

`Needs Clarification`

A valid leave request was then submitted by Andi Pratama.

Result:

`Pending Approval`

An additional incomplete test request was also created during manual testing and remained in the database with the Needs Clarification status.

### 19.2 Approval

Farhan Akbar, using employee ID `EMP006` and the Manager role, approved the valid leave request.

Approval comment:

`Approved for testing.`

Result:

`Approved`

### 19.3 Execution

The execute action was triggered from the request detail page.

Recorded result:

- Execution ID: 1.
- Action type: `leave_request`.
- Execution status: `succeeded`.
- Attempt count: 1.

The mock HR integration returned an external reference:

`c76c1017-2545-4598-9c16-dff972ee33f3`

This reference belongs to the simulated mock operation. The request was not submitted to a real HR system.

### 19.4 Idempotency Replay

The same execution was triggered again through the backend.

The response indicated:

```text
success=True
already_processed=True
Execution was already completed.
```

The existing execution record remained:

- Status: `succeeded`.
- Attempt count: 1.

No second execution attempt was created.

### 19.5 Audit Verification

The request audit history contained six events in chronological order:

1. `request_submitted`
2. `request_processing_started`
3. `request_classified`
4. `approval_submitted`
5. `execution_started`
6. `execution_succeeded`

The successful execution replay did not create another audit event.

---

## 20. Security and Reliability Considerations

### 20.1 Separation of AI and Business Logic

AI-generated classification output is not treated as an authorization decision.

The backend independently validates information, evaluates policies, verifies approvals, and controls execution.

### 20.2 Untrusted Request Descriptions

Employee request descriptions are treated as untrusted input.

Instructions embedded in request descriptions must not override the system prompt, business rules, approval requirements, or backend execution controls.

### 20.3 Transactional Approval Processing

Approval operations use SQLite transaction handling to maintain consistency when processing approval decisions.

### 20.4 Execution Idempotency

The execution service uses stable idempotency keys and existing execution records to avoid repeating successful operations.

### 20.5 Unknown Outcome Protection

Unknown execution outcomes are not automatically retried.

This prevents the system from blindly repeating an external operation when its actual outcome cannot be confirmed.

### 20.6 Environment Variable Management

Sensitive configuration such as the Gemini API key is stored in `.env`.

The `.gitignore` configuration excludes `.env` and other local development artifacts.

### 20.7 Current Authentication Limitation

The project does not implement production authentication or role-based access control backed by a real identity provider.

Employee IDs are used to simulate actors for demonstration and testing.

A production implementation would require authentication, secure session management, and server-side identity verification.

---

## 21. Known Limitations

The current implementation is a working prototype and has several limitations.

### 21.1 No Production Enterprise Integrations

ERP, IT, HR, and procurement operations are simulated through mock integrations.

The project does not connect to real enterprise systems.

### 21.2 Supporting Document Reference

The database contains a `document_ref` column, but the current request schema, service, and frontend do not implement the complete supporting document reference workflow.

There is no implemented file upload API.

### 21.3 Authentication

There is no production authentication system.

Employee IDs simulate the identity of request submitters and approvers.

### 21.4 External Operation Persistence

Mock ERP payment records persist in SQLite.

Mock IT, HR, and procurement side effects are not stored as durable external-system state.

### 21.5 Reconciliation Workflow

Unknown execution outcomes are protected from automatic retry.

However, the application does not yet provide a complete reconciliation resolution endpoint or administrative reconciliation interface.

### 21.6 Pending Execution Recovery

An execution that remains pending after a process crash may block another execution attempt.

There is no automated stale-pending recovery mechanism.

### 21.7 Dashboard Data Scope

The dashboard category summary retrieves a limited request set.

The current search behavior operates on the data available to the frontend rather than implementing a complete server-side search workflow.

### 21.8 Validation Improvements

Further work may be needed to standardize monetary input validation between the request validation service and policy parser.

Strict lexical validation of date formats may also be improved.

### 21.9 Audit Actor Identity

Execution audit events may have a null actor because the project does not yet have a production authentication mechanism to identify the executing user.

### 21.10 Dependency Deprecations

The final test run produced three dependency deprecation warnings. They do not currently prevent the test suite from passing.

---

## 22. Future Improvements

Potential future improvements include:

1. Implement production authentication and authorization.
2. Integrate real ERP, HR, IT, and procurement APIs.
3. Implement supporting document upload and document reference handling.
4. Add a reconciliation management interface.
5. Implement safe recovery for stale pending executions.
6. Improve monetary and date validation consistency.
7. Add more comprehensive audit actor information.
8. Add server-side dashboard filtering and pagination.
9. Improve automated integration testing with external-system simulators.
10. Resolve the remaining dependency deprecation warnings.
11. Add monitoring and structured application logging.
12. Introduce production database infrastructure when required.
13. Add notification support for pending approvals and completed requests.

These items are future improvements and are not claimed as completed functionality.

---

## 23. Development Decisions

Several implementation decisions were made to keep the prototype predictable and maintainable.

### 23.1 FastAPI

FastAPI was selected to provide a structured REST API with Pydantic integration and automatic API documentation.

### 23.2 SQLite

SQLite was selected as a lightweight relational database suitable for local development and prototype testing.

It allows the project to demonstrate persistent request, approval, execution, and audit records without requiring a separate database server.

### 23.3 Vanilla JavaScript

The frontend uses vanilla JavaScript rather than a frontend framework.

This keeps the frontend implementation straightforward and avoids introducing additional framework dependencies.

### 23.4 Deterministic Policy Engine

Business policy evaluation is implemented in Python rather than delegated to the LLM.

This provides predictable approval routing and makes the policy behavior easier to test.

### 23.5 Mock Integrations

Mock integrations allow the project to demonstrate enterprise workflow execution without requiring access to real ERP, IT, HR, or procurement systems.

### 23.6 Idempotency and Reconciliation

Idempotency and explicit handling of unknown outcomes were implemented to reduce the risk of duplicate external side effects.

The system favors safe blocking and reconciliation over blind retries when execution results are uncertain.

---

## 24. Project Status

The main implementation phases have been completed:

- Phase 1: Project setup and database initialization.
- Phase 2: Request intake, validation, and AI classification.
- Phase 3: Deterministic policy routing and approval workflow.
- Phase 4: Mock integrations, execution, and idempotency.
- Phase 5: Error handling, retry, and audit functionality.
- Phase 6: Frontend implementation and integration verification.
- Phase 7: Testing, bug fixing, and final verification.

The final automated test suite passed:

**200 passed, 3 warnings, 0 failures.**

Manual end-to-end verification also confirmed the request submission, approval, mock execution, idempotency replay, and audit history workflow.

OpsFlow AI is a functional prototype demonstrating an agentic workforce automation architecture with AI-assisted request understanding and deterministic backend-controlled business operations.

The system is not yet a production-ready enterprise automation platform because production authentication, real enterprise integrations, complete reconciliation management, and other operational requirements remain outside the current implementation scope.

---

## 25. Conclusion

OpsFlow AI demonstrates how an AI-assisted workflow automation system can process natural language requests while maintaining deterministic business controls.

The project combines:

- Natural language understanding.
- Structured information extraction.
- Deterministic validation.
- Policy-based approval routing.
- Multi-level approval workflows.
- Controlled mock execution.
- Idempotent operation handling.
- Failure and reconciliation protection.
- Audit logging.
- Web-based operational monitoring.

The central design decision is to use AI for interpretation while keeping consequential business decisions and execution under deterministic backend control.

This approach provides a foundation for developing safer, more transparent, and more maintainable agentic automation systems for internal business operations.
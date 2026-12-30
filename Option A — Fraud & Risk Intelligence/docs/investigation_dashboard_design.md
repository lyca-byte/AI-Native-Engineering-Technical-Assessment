# RiskLens — Investigation Dashboard Design

## 1. Overview

Phase 10 implements the web-based Investigation Dashboard for RiskLens. The dashboard provides a user interface for reviewing customer risk assessments, examining supporting activity evidence, comparing detection methods, and recording investigation outcomes.

The implementation uses the existing FastAPI backend and API endpoints. It does not duplicate risk-scoring, anomaly-detection, or evaluation logic in the web layer.

### Technology

- FastAPI — web application and API routing.
- Jinja2 — HTML template rendering.
- HTML — page structure.
- CSS — dashboard styling and layout.
- JavaScript — API communication and dynamic page updates.
- Existing REST API — customer data, risk assessments, review queue, method comparison, data quality, and investigation reviews.

## 2. Architecture and File Responsibilities

The dashboard separates HTML page routing from the existing API routing.

### 2.1 Web Routes

**File:** `app/web/routes.py`

Responsibilities:

- Initialize the Jinja2 template renderer using `settings.TEMPLATE_DIR`.
- Define the HTML dashboard route at `GET /dashboard`.
- Define the customer investigation page at `GET /customers/{customer_id}`.
- Pass the required template context, including the application name and customer ID.

The web routes only render HTML pages. Data retrieval and business logic remain in the API layer.

### 2.2 Main Application Integration

**File:** `app/main.py`

Responsibilities:

- Initialize the FastAPI application.
- Register the existing API routers.
- Register the web page router.
- Mount static files using the `/static` URL prefix.
- Preserve the existing root (`/`) and health (`/health`) endpoints.

The dashboard is accessible through `/dashboard`, the login page through `/login`, and existing business API endpoints remain under `/api`. Dashboard and customer detail pages require an authenticated analyst session.

### 2.3 HTML Templates

**Directory:** `app/templates/`

| File | Responsibility |
|---|---|
| `base.html` | Shared page layout, navigation, header, and CSS reference. |
| `dashboard.html` | Main dashboard, summary cards, review queue, method comparison, and data quality sections. |
| `customer_detail.html` | Customer profile, risk assessment, activity history, investigation review form, and previous reviews. |

The templates use Jinja2 inheritance to share the common layout.

### 2.4 CSS

**File:** `app/static/css/dashboard.css`

Responsibilities:

- Define the dashboard layout and visual presentation.
- Style navigation, header, summary cards, tables, forms, and other dashboard components.
- Provide consistent styling across the dashboard and customer detail pages.

### 2.5 JavaScript

**Directory:** `app/static/js/`

| File | Responsibility |
|---|---|
| `dashboard.js` | Retrieve and display dashboard information, review queue, method comparison, and data quality. |
| `customer-detail.js` | Retrieve customer details, render customer activity and risk evidence, display previous reviews, and submit investigation outcomes. |

JavaScript communicates with the existing REST API instead of implementing separate backend business logic.

## 3. Dashboard API Integration

The dashboard uses the following existing endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /api/customers` | Retrieve customer information for the dashboard. |
| `GET /api/customers/{customer_id}` | Retrieve customer profile and investigation history. |
| `GET /api/customers/{customer_id}/risk` | Retrieve customer risk assessment. |
| `GET /api/review-queue` | Retrieve the investigation queue using the selected method. |
| `GET /api/method-comparison` | Retrieve the comparison between Rule-Based and Isolation Forest methods. |
| `GET /api/data-quality` | Retrieve data quality information. |
| `POST /api/customers/{customer_id}/reviews` | Submit an investigation outcome. |

The review queue supports two ranking methods:

- Rule-Based Risk Scoring.
- Isolation Forest.

Their scores have different meanings and are displayed separately. The dashboard does not treat an anomaly score as equivalent to a rule-based risk score.

## 4. Customer Investigation Detail

The customer detail page displays:

- Customer profile and account information.
- Rule-Based risk assessment.
- Isolation Forest anomaly assessment.
- Risk reason codes and supporting evidence.
- Login event history.
- Transaction history.
- Device history.
- Previous investigation reviews.

Activity history is retrieved from the existing customer detail API response.

Risk assessment information includes its assessment status and relevant metadata. Missing or insufficient evidence is not automatically interpreted as a zero-risk finding.

## 5. Investigation Review Workflow

The customer detail page provides a form for recording an analyst's investigation outcome.

Supported outcomes:

- `confirmed_fraud`
- `confirmed_legitimate`
- `inconclusive`

The workflow is:

1. The analyst opens a customer's investigation detail page.
2. The analyst reviews customer information, activity history, risk assessments, and evidence.
3. The analyst selects an investigation outcome.
4. The analyst may enter an analyst comment.
5. The frontend submits the information to `POST /api/customers/{customer_id}/reviews`.
6. The backend saves the investigation review as an `InvestigationReview` record.
7. The customer detail page refreshes its investigation status and previous review history.

**Important distinction:** `InvestigationReview` is used for operational investigation records. It is separate from `ReviewedOutcome`, which remains reserved for evaluation purposes. Operational investigation submissions do not modify the evaluation labels used by Phase 8.

## 6. Implementation Corrections

During browser testing, several mismatches between the customer detail HTML table headers and JavaScript-rendered fields were identified.

The original JavaScript rendering did not fully match the HTML table structures.

Corrections made in `customer-detail.js`:

- Login history columns were reordered to match the HTML headers.
- Transaction history was updated to include `transaction_id`.
- Device history was updated to include `first_seen_at`.
- The risk assessment status element reference was corrected from `customer-status` to `risk-status`.

These changes ensured that the displayed information matched the intended table columns and page structure.

The corrected implementation was tested in the browser and confirmed by the user.

## 7. Date and Timestamp Formatting

The dashboard displays dates using the `DD/MM/YYYY` format, which is suitable for the Indonesian display context.

Timestamp storage and backend data representation continue to use ISO 8601 with UTC normalization where applicable.

Display formatting does not change the underlying stored timestamp.

## 8. Testing and Verification

### 8.1 Template Compilation

The following templates were compiled successfully using Jinja2:

- `base.html`
- `dashboard.html`
- `customer_detail.html`

### 8.2 JavaScript Syntax

Both JavaScript files passed Node.js syntax checks:

- `dashboard.js`
- `customer-detail.js`

### 8.3 Application Integration

FastAPI application compilation succeeded.

The following routes and static resources were verified using FastAPI TestClient:

| Resource | Result |
|---|---|
| `/dashboard` | HTTP 200, HTML |
| `/customers/CUST0001` | HTTP 200, HTML template rendering |
| `/static/css/dashboard.css` | HTTP 200, CSS |
| `/static/js/dashboard.js` | HTTP 200, JavaScript |
| `/static/js/customer-detail.js` | HTTP 200, JavaScript |

The customer ID used in the route smoke test verified template rendering, not the existence of that particular customer in the database.

### 8.4 Browser Testing

User-confirmed browser tests:

- Customer detail page rendered successfully.
- Customer login, transaction, and device history tables displayed correctly after the JavaScript corrections.
- Dashboard page functioned correctly.
- Investigation Review submission successfully saved the analyst comment.
- Submitted reviews appeared in Previous Investigation Reviews.
- Investigation status updated according to the submitted outcome.

### 8.5 Full Regression Test

Command:

`python -m pytest -v`

Result:

**300 passed, 0 failed, 0 skipped, 1 warning in 37.83s** pada final Phase 12 regression run.

There were no failing tests.

The only warning was a non-blocking deprecation warning from the installed Starlette TestClient dependency concerning the `anyio.abc.BlockingPortal` alias. It did not affect the test results.

## 9. Phase 10 Completion Summary

Phase 10 implements the RiskLens Investigation Dashboard and connects it to the existing backend API.

Completed components:

- Jinja2 web page routes.
- Shared base template.
- Dashboard template.
- Customer detail template.
- Dashboard CSS.
- Dashboard JavaScript.
- Customer detail JavaScript.
- Static file mounting.
- Customer investigation information display.
- Risk assessment and evidence display.
- Investigation review submission and history display.
- Browser verification.
- Full regression testing.

The implementation reuses the existing backend services and preserves the separation between operational investigation reviews and evaluation-only reviewed outcomes.

The dashboard does not establish that a customer is definitively fraudulent. Risk assessments and anomaly rankings are intended to support analyst investigation and prioritization.



## 10. Authentication and Request Protection

Phase 11 added the analyst login workflow to the web application:

- `GET /login` renders the login form.
- `POST /login` verifies the configured analyst credentials and establishes a signed session.
- `POST /logout` ends the analyst session and requires CSRF validation.
- Unauthenticated browser requests to protected dashboard/customer pages are redirected to `/login`.
- Unauthenticated business API requests receive HTTP 401.
- Investigation review submission requires the session CSRF token in `X-CSRF-Token`.

The frontend handles HTTP 401 responses by redirecting the analyst to `/login`. The browser does not store credentials in localStorage or sessionStorage.

## 11. Final Regression Evidence

The initial Phase 10 regression baseline was 230 passed with one warning. After Phase 11 security and Phase 12 testing were completed, the final project regression was rerun:

```powershell
python -m pytest -v
```

Result: **300 passed, 0 failed, 0 skipped, 1 non-blocking deprecation warning in 37.83 seconds**.

The warning is from Starlette TestClient/AnyIO concerning the `anyio.abc.BlockingPortal` alias. It did not affect the test result.

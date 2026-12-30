
# OpsFlow AI — Execution Evidence

## 1. Purpose

This document records the execution and verification evidence for **OpsFlow AI — Agentic Workforce Automation (Option C)**.

The evidence covers automated testing, database and API verification, manual end-to-end workflow testing, approval handling, mock execution, idempotency, and audit logging.

The results demonstrate the behaviour of the local prototype. They do not represent a production deployment or successful integration with real enterprise systems.

## 2. Test Environment

| Item | Environment |
|---|---|
| Project | OpsFlow AI — Agentic Workforce Automation |
| Python | 3.10.0 |
| Test Framework | pytest 8.4.2 |
| Pluggy | 1.6.0 |
| Backend | FastAPI |
| Database | SQLite |
| Frontend | HTML, CSS, Vanilla JavaScript |
| AI Integration | Google Gemini via Interactions API |
| Integration Mode | Mock enterprise integrations |

The application was developed and tested in a local virtual environment.

The Gemini API key is configured through the local `.env` file. Secret values are excluded from source control and should not appear in screenshots or shared evidence.

## 3. Automated Test Evidence

### 3.1 Final Full Test Suite

The final recorded test execution completed successfully.

| Test Result | Count |
|---|---:|
| Tests Collected | 200 |
| Passed | 200 |
| Failed | 0 |
| Warnings | 3 |
| Execution Time | 15.09 seconds |

Recorded environment:

- Python 3.10.0
- pytest 8.4.2
- pluggy 1.6.0

**Outcome:** All 200 tests passed with zero failures.

### 3.2 Recorded Test Checkpoints

The following test results were recorded during development.

| Development Checkpoint | Result |
|---|---:|
| Phase 2 — Request intake, classification, and request API tests | 12 passed |
| Phase 3 — Policy, approval service, and approval API tests | 67 passed in the full suite |
| Phase 4 — Execution service tests | 8 passed |
| Phase 4 — Mock integration tests | 30 passed |
| Phase 4 — Full test suite | 105 passed |
| Phase 5 — Full test suite | 145 passed |
| Phase 7.1 — Policy and request tests | 45 passed |
| Phase 7.3 — Approval tests | 22 passed |
| Phase 7.4 — Request and execution idempotency tests | 14 passed |
| Phase 7.5 — Mock integration tests | 30 passed |
| Final full test suite | 200 passed, 3 warnings |

These results represent different testing stages and test selections. They should not be added together as a unique test count.

### 3.3 Test Warnings

The final test execution reported three deprecation warnings:

1. OpenTelemetry `_logs` is deprecated. The warning recommends using `opentelemetry.logs`.
2. Starlette `TestClient` usage with `httpx` is deprecated. The warning recommends using `httpx2`.
3. `HTTP_422_UNPROCESSABLE_ENTITY` is deprecated. The warning recommends using `HTTP_422_UNPROCESSABLE_CONTENT`.

These warnings did not cause test failures. They remain maintenance considerations for future dependency updates.

## 4. Database and API Verification

### 4.1 Database Initialisation

The SQLite database was successfully initialised and checked.

The recorded database contained six tables:

1. `approvals`
2. `audit_logs`
3. `employees`
4. `executions`
5. `mock_erp_payments`
6. `requests`

The `mock_erp_payments` table was also checked, and its nine columns were verified.

The database uses relational constraints and uniqueness rules to support approval, execution, and mock payment workflows.

### 4.2 API Endpoint Verification

The backend provides the following endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Backend health check |
| POST | `/api/v1/requests` | Submit an operational request |
| POST | `/api/v1/requests/{request_id}/approvals` | Submit an approval decision |
| GET | `/api/v1/requests/{request_id}` | Retrieve request details |
| GET | `/api/v1/requests/{request_id}/execution` | Retrieve execution details |
| GET | `/api/v1/requests/{request_id}/audit` | Retrieve audit history |
| POST | `/api/v1/requests/{request_id}/execute` | Execute an approved request |

### 4.3 CORS Verification

CORS behaviour was manually checked.

| Origin | Result | HTTP Status |
|---|---|---:|
| `http://127.0.0.1:5500` | Allowed | 200 |
| `http://localhost:3000` | Rejected | 400 |

The configured local frontend origin was accepted, while an unconfigured origin was rejected.

## 5. Manual End-to-End Workflow Evidence

A leave-request workflow was manually tested through the frontend and backend.

### 5.1 Request Submission

A valid leave request was submitted for Andi Pratama (EMP001).

| Item | Recorded Result |
|---|---|
| Request ID | `6ac18a72-0070-486c-9df0-89c90153b7b3` |
| Employee | Andi Pratama |
| Employee ID | EMP001 |
| Category | Leave Request |
| Initial Status | Pending Approval |

An incomplete leave request was also submitted:

`54765223-3c6d-4cbf-b93d-62a34d8bfde9`

The system correctly assigned the **Needs Clarification** status.

Another incomplete test request was accidentally submitted and remained in the database:

`bde8485c-e0a3-4e65-91b4-d40f14a7eb1d`

This request also had the **Needs Clarification** status and was not approved or executed.

### 5.2 Approval Workflow

The valid leave request was approved by Farhan Akbar (EMP006), whose configured role is Manager.

| Item | Recorded Result |
|---|---|
| Approver | Farhan Akbar |
| Employee ID | EMP006 |
| Role | Manager |
| Approval Comment | Approved for testing. |
| Resulting Request Status | Approved |

This verified the approval workflow using a Manager employee account.

### 5.3 Mock Execution

After the request was approved, the Execute action was triggered from the request detail page.

| Item | Recorded Result |
|---|---|
| Execution ID | 1 |
| Action Type | `leave_request` |
| Execution Status | `succeeded` |
| Attempt Count | 1 |
| Mock HR External Reference | `c76c1017-2545-4598-9c16-dff972ee33f3` |

The operation completed successfully within the mock integration environment.

This result does not represent a real leave submission to an external HR platform.

### 5.4 Idempotency Replay

The same execution request was submitted again.

The recorded replay response contained:

```text
success=True
already_processed=True
Message: Execution was already completed.
```

The execution record remained unchanged:

| Item | Result |
|---|---|
| Execution Status | `succeeded` |
| Attempt Count | 1 |
| Duplicate Execution | Not Created |
| Additional Audit Event | Not Created |

The system returned the stored successful execution result instead of initiating another integration operation.

**Outcome:** The manual replay check confirmed the expected idempotency behaviour.

### 5.5 Audit History

The valid leave request contained six audit events in chronological order.

| Order | Event | Actor |
|---:|---|---|
| 1 | `request_submitted` | EMP001 |
| 2 | `request_processing_started` | EMP001 |
| 3 | `request_classified` | EMP001 |
| 4 | `approval_submitted` | EMP006 |
| 5 | `execution_started` | NULL |
| 6 | `execution_succeeded` | NULL |

The execution events have a NULL actor because the prototype does not implement production authentication or an authenticated execution actor identity.

The replay operation did not create an additional audit event.

## 6. Execution Safety and Failure Handling

The implementation and automated tests cover several execution safeguards.

### 6.1 Approval Verification

- Required approvals are checked before a new execution is claimed.
- All required approver roles must approve the request.
- Failed execution retries must pass approval verification again.
- Previously successful executions can return their stored result without repeating the operation.

### 6.2 Idempotency Protection

- Stable idempotency keys are generated using UUID5.
- Existing successful executions return their stored results.
- Pending executions block duplicate execution attempts.
- Database uniqueness constraints help prevent duplicate mock ERP payment records.

### 6.3 Failure and Timeout Handling

The system distinguishes known failures from unknown execution outcomes.

- Known failures are recorded as failed executions.
- Timeouts and unexpected outcomes are treated as unknown.
- Unknown outcomes require reconciliation.
- Unknown executions are not automatically retried.

This approach reduces the risk of duplicate external operations when the system cannot determine whether an operation was completed.

## 7. Known Limitations

The execution evidence must be interpreted within the following limitations.

1. **Mock Integrations:** ERP, HR, IT, and procurement operations are simulated. No real enterprise system operation is demonstrated.

2. **Prototype Authentication:** Employee IDs simulate user identities. Production-grade authentication and identity management are not implemented.

3. **Audit Actor Limitation:** Execution audit events may contain a NULL actor because authenticated execution identity is not implemented.

4. **Unknown Execution Recovery:** Unknown outcomes require reconciliation. Automated reconciliation and stale-pending recovery are not implemented.

5. **Persistence Differences:** Mock ERP payment records are persisted in SQLite. Other mock operational integrations do not persist real external side effects.

6. **Supporting Documents:** The database contains a `document_ref` column, but a complete supporting-document reference and upload workflow is not implemented in the request schema, service, or frontend.

7. **Deployment Scope:** The application was developed and verified locally. It is not claimed to be deployed as a production enterprise automation platform.

8. **Test Coverage:** Passing automated tests demonstrate the tested behaviours. They do not prove that every possible production scenario or every assessment acceptance criterion has been implemented.

## 8. Recommended Evidence Attachments

The following screenshots or terminal captures can be attached to the assessment as supporting evidence.

| Evidence ID | Suggested Capture | Purpose |
|---|---|---|
| E-01 | Terminal showing final `python -m pytest -v` output | Demonstrates 200 passed tests and zero failures |
| E-02 | Application dashboard in the browser | Demonstrates frontend availability |
| E-03 | Request detail page for the valid leave request | Demonstrates request information and Approved status |
| E-04 | Approval history on the request detail page | Demonstrates Manager approval |
| E-05 | Execution details on the request detail page | Demonstrates successful mock execution |
| E-06 | Terminal or API response from repeated execution | Demonstrates idempotency replay |
| E-07 | Audit history for the valid leave request | Demonstrates chronological workflow events |
| E-08 | CORS verification output | Demonstrates allowed and rejected origins |

Only genuine screenshots and terminal captures from the actual project environment should be attached.

Do not present recreated or illustrative output as actual execution evidence. If a screenshot or terminal capture is unavailable, describe the verification result without claiming that a screenshot is attached.

## 9. Overall Verification Summary

OpsFlow AI completed its recorded final automated test execution with:

- **200 tests passed**
- **3 warnings**
- **0 failures**
- **15.09 seconds execution time**

The manual leave-request walkthrough demonstrated:

- Request submission.
- Clarification handling for incomplete input.
- Manager approval.
- Successful mock execution.
- Idempotency replay.
- Chronological audit history.

The results support the conclusion that the tested prototype workflow functions as intended within its local mock-integration scope.

They do not establish production readiness or successful integration with real ERP, HR, IT, or procurement systems.

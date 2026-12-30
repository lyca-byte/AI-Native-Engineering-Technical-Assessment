import json

import pytest

from app.db import database
from app.schemas.approval import ApprovalSubmission
from app.schemas.classification import ClassificationResult
from app.schemas.request import RequestSubmission
from app.services import approval_service
from app.services import execution_service
from app.services import request_service


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for execution tests."""
    database_path = tmp_path / "test_execution.db"

    monkeypatch.setattr(
        database,
        "get_database_path",
        lambda: database_path,
    )

    database.initialize_database()

    employees = [
        ("EMP001", "Andi Pratama", "Staff"),
        ("EMP006", "Farhan Akbar", "Manager"),
        ("EMP007", "Gita Maharani", "Finance Approver"),
        ("EMP008", "Hendra Wijaya", "IT Admin"),
        ("EMP009", "Manager Kedua", "Manager"),
    ]

    timestamp = "2026-12-31T00:00:00+00:00"

    with database.get_connection() as connection:
        connection.executemany(
            """
            INSERT INTO employees (
                employee_id,
                full_name,
                role,
                is_active,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, 1, ?, ?)
            """,
            [
                (
                    employee_id,
                    full_name,
                    role,
                    timestamp,
                    timestamp,
                )
                for employee_id, full_name, role in employees
            ],
        )

    return database_path


@pytest.fixture
def invoice_request(monkeypatch):
    """Create an invoice request requiring Finance approval."""
    classification = ClassificationResult(
        category="invoice_payment",
        confidence=0.95,
        extracted_data={
            "vendor": "ABC Supplies",
            "invoice_number": "INV-EXEC-001",
            "amount": "12,500,000",
            "currency": "IDR",
            "due_date": "2027-01-15",
        },
    )

    monkeypatch.setattr(
        request_service,
        "classify_request",
        lambda description: classification,
    )

    submission = RequestSubmission(
        employee_id="EMP001",
        description=(
            "Please pay invoice INV-EXEC-001 for ABC Supplies "
            "amounting to IDR 12,500,000."
        ),
        submission_key="execution-test-invoice-001",
    )

    result = request_service.submit_request(submission)

    assert result.status == "Pending Approval"

    return result.request_id


def approve_invoice(request_id):
    """Approve an invoice request using the Finance Approver."""
    result = approval_service.submit_approval(
        request_id,
        ApprovalSubmission(
            approver_employee_id="EMP007",
            decision="approved",
            comments="Invoice verified.",
        ),
    )

    assert result.status == "Approved"

    return result


def get_request_status(request_id):
    """Retrieve the current request status."""
    with database.get_connection() as connection:
        row = connection.execute(
            """
            SELECT status
            FROM requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

    return row["status"] if row else None


def get_execution_record(request_id):
    """Retrieve the execution record for a request."""
    with database.get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                execution_id,
                request_id,
                action_type,
                idempotency_key,
                status,
                attempt_count,
                tool_response_json
            FROM executions
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

    return dict(row) if row else None


def get_audit_count(request_id, action):
    """Count audit events for a specific request and action."""
    with database.get_connection() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM audit_logs
            WHERE request_id = ?
              AND action = ?
            """,
            (request_id, action),
        ).fetchone()

    return row["total"]


def test_unapproved_request_cannot_be_executed(
    test_database,
    invoice_request,
    monkeypatch,
):
    """A request must not execute before receiving approval."""
    integration_called = False

    def fake_payment(**kwargs):
        nonlocal integration_called
        integration_called = True
        return {"payment_id": "PAY-001"}

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        fake_payment,
    )

    with pytest.raises(
        execution_service.ExecutionNotAllowedError
    ):
        execution_service.execute_request(invoice_request)

    assert integration_called is False
    assert get_request_status(invoice_request) == "Pending Approval"
    assert get_execution_record(invoice_request) is None


def test_approved_invoice_executes_successfully(
    test_database,
    invoice_request,
    monkeypatch,
):
    """An approved invoice should execute and complete the request."""
    approve_invoice(invoice_request)

    integration_calls = []

    def fake_payment(**kwargs):
        integration_calls.append(kwargs)

        return {
            "payment_id": "PAY-EXEC-001",
            "status": "paid",
        }

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        fake_payment,
    )

    result = execution_service.execute_request(invoice_request)

    assert result["success"] is True
    assert result["already_processed"] is False

    assert result["execution"]["outcome"] == "succeeded"

    assert get_request_status(invoice_request) == "Completed"

    execution = get_execution_record(invoice_request)

    assert execution["status"] == "succeeded"
    assert execution["attempt_count"] == 1
    assert len(execution["idempotency_key"]) > 0

    assert len(integration_calls) == 1

    assert get_audit_count(
        invoice_request,
        "execution_started",
    ) == 1

    assert get_audit_count(
        invoice_request,
        "execution_succeeded",
    ) == 1


def test_successful_execution_is_idempotent(
    test_database,
    invoice_request,
    monkeypatch,
):
    """Executing a completed request again must not call integration."""
    approve_invoice(invoice_request)

    integration_calls = []

    def fake_payment(**kwargs):
        integration_calls.append(kwargs)

        return {
            "payment_id": "PAY-EXEC-002",
            "status": "paid",
        }

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        fake_payment,
    )

    first_result = execution_service.execute_request(invoice_request)
    second_result = execution_service.execute_request(invoice_request)

    assert first_result["success"] is True
    assert first_result["already_processed"] is False

    assert second_result["success"] is True
    assert second_result["already_processed"] is True

    assert len(integration_calls) == 1

    execution = get_execution_record(invoice_request)

    assert execution["status"] == "succeeded"
    assert execution["attempt_count"] == 1

    assert get_request_status(invoice_request) == "Completed"


def test_successful_execution_replay_does_not_require_approval(
    test_database,
    invoice_request,
    monkeypatch,
):
    """
    A successful execution can be replayed without approval records.

    Replaying must return the stored result without calling
    the integration a second time.
    """
    approve_invoice(invoice_request)

    integration_calls = []

    def fake_payment(**kwargs):
        integration_calls.append(kwargs)

        return {
            "payment_id": "PAY-EXEC-005",
            "status": "paid",
        }

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        fake_payment,
    )

    first_result = execution_service.execute_request(invoice_request)

    assert first_result["success"] is True
    assert first_result["already_processed"] is False

    assert len(integration_calls) == 1

    # Simulate approval records becoming unavailable after completion.
    with database.get_connection() as connection:
        connection.execute(
            """
            DELETE FROM approvals
            WHERE request_id = ?
            """,
            (invoice_request,),
        )

    second_result = execution_service.execute_request(invoice_request)

    assert second_result["success"] is True
    assert second_result["already_processed"] is True

    assert second_result["execution"] == first_result["execution"]

    # The integration must not be invoked again.
    assert len(integration_calls) == 1

    execution = get_execution_record(invoice_request)

    assert execution["status"] == "succeeded"
    assert execution["attempt_count"] == 1

    assert get_request_status(invoice_request) == "Completed"

    # Replay must not create another execution-started audit event.
    assert get_audit_count(
        invoice_request,
        "execution_started",
    ) == 1

    assert get_audit_count(
        invoice_request,
        "execution_succeeded",
    ) == 1


def test_failed_execution_can_be_retried(
    test_database,
    invoice_request,
    monkeypatch,
):
    """A known failure can be retried using the same idempotency key."""
    approve_invoice(invoice_request)

    integration_calls = []

    def fake_payment(**kwargs):
        integration_calls.append(kwargs)

        if len(integration_calls) == 1:
            raise execution_service.MockERPFailureError(
                "Mock ERP service is unavailable."
            )

        return {
            "payment_id": "PAY-EXEC-003",
            "status": "paid",
        }

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        fake_payment,
    )

    with pytest.raises(execution_service.ExecutionError):
        execution_service.execute_request(invoice_request)

    failed_execution = get_execution_record(invoice_request)

    assert failed_execution["status"] == "failed"
    assert failed_execution["attempt_count"] == 1
    assert get_request_status(invoice_request) == "Failed"

    first_idempotency_key = failed_execution["idempotency_key"]

    result = execution_service.execute_request(invoice_request)

    assert result["success"] is True
    assert result["already_processed"] is False

    retried_execution = get_execution_record(invoice_request)

    assert retried_execution["status"] == "succeeded"
    assert retried_execution["attempt_count"] == 2

    assert (
        retried_execution["idempotency_key"]
        == first_idempotency_key
    )

    assert len(integration_calls) == 2
    assert get_request_status(invoice_request) == "Completed"

    assert get_audit_count(
        invoice_request,
        "execution_started",
    ) == 2


def test_failed_execution_retry_requires_approval_again(
    test_database,
    invoice_request,
    monkeypatch,
):
    """A failed execution must not retry after its approval is removed."""
    approve_invoice(invoice_request)

    def fake_payment(**kwargs):
        raise execution_service.MockERPFailureError(
            "Mock ERP service is unavailable."
        )

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        fake_payment,
    )

    with pytest.raises(execution_service.ExecutionError):
        execution_service.execute_request(invoice_request)

    assert get_request_status(invoice_request) == "Failed"

    # Simulate approval records becoming unavailable or invalid.
    with database.get_connection() as connection:
        connection.execute(
            """
            DELETE FROM approvals
            WHERE request_id = ?
            """,
            (invoice_request,),
        )

    with pytest.raises(
        execution_service.ExecutionNotAllowedError
    ):
        execution_service.execute_request(invoice_request)

    execution = get_execution_record(invoice_request)

    assert execution["status"] == "failed"
    assert execution["attempt_count"] == 1

    assert get_request_status(invoice_request) == "Failed"


def test_timeout_requires_reconciliation_and_blocks_retry(
    test_database,
    invoice_request,
    monkeypatch,
):
    """An unknown execution outcome must not be retried automatically."""
    approve_invoice(invoice_request)

    integration_calls = []

    def fake_payment(**kwargs):
        integration_calls.append(kwargs)

        raise execution_service.MockERPTimeoutError(
            "Mock ERP response timed out."
        )

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        fake_payment,
    )

    with pytest.raises(
        execution_service.ExecutionReconciliationRequiredError
    ):
        execution_service.execute_request(invoice_request)

    execution = get_execution_record(invoice_request)

    assert execution["status"] == "unknown"
    assert execution["attempt_count"] == 1

    assert get_request_status(invoice_request) == (
        "Reconciliation Required"
    )

    with pytest.raises(
        execution_service.ExecutionReconciliationRequiredError
    ):
        execution_service.execute_request(invoice_request)

    assert len(integration_calls) == 1

    execution = get_execution_record(invoice_request)

    assert execution["status"] == "unknown"
    assert execution["attempt_count"] == 1


def test_execution_reuses_stable_idempotency_key(
    test_database,
    invoice_request,
):
    """The same request and action must generate the same key."""
    first_key = execution_service.generate_idempotency_key(
        invoice_request,
        "invoice_payment",
    )

    second_key = execution_service.generate_idempotency_key(
        invoice_request,
        "invoice_payment",
    )

    different_action_key = (
        execution_service.generate_idempotency_key(
            invoice_request,
            "system_access",
        )
    )

    assert first_key == second_key
    assert first_key != different_action_key


def test_execution_response_is_persisted(
    test_database,
    invoice_request,
    monkeypatch,
):
    """The successful integration response must be stored in SQLite."""
    approve_invoice(invoice_request)

    expected_response = {
        "payment_id": "PAY-EXEC-004",
        "status": "paid",
    }

    monkeypatch.setattr(
        execution_service,
        "process_invoice_payment",
        lambda **kwargs: expected_response,
    )

    execution_service.execute_request(invoice_request)

    execution = get_execution_record(invoice_request)

    stored_response = json.loads(
        execution["tool_response_json"]
    )

    assert stored_response["success"] is True
    assert stored_response["outcome"] == "succeeded"

    assert (
        stored_response["integration_result"]
        == expected_response
    )
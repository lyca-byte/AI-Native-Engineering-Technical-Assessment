
import json

import pytest

from app.db import database
from app.schemas.approval import ApprovalSubmission
from app.schemas.classification import ClassificationResult
from app.schemas.request import RequestSubmission
from app.services import request_service
from app.services import approval_service
from app.services.classification_service import ClassificationServiceError


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for approval tests."""
    database_path = tmp_path / "test_approval.db"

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
    """Create a request requiring Finance Approver approval."""
    classification = ClassificationResult(
        category="invoice_payment",
        confidence=0.95,
        extracted_data={
            "vendor": "ABC Supplies",
            "invoice_number": "INV-100",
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
            "Please pay invoice INV-100 for ABC Supplies "
            "amounting to IDR 12,500,000."
        ),
        submission_key="approval-test-invoice-001",
    )

    result = request_service.submit_request(submission)

    assert result.status == "Pending Approval"

    return result.request_id


@pytest.fixture
def equipment_request(monkeypatch):
    """Create an equipment request requiring two approver roles."""
    classification = ClassificationResult(
        category="equipment_request",
        confidence=0.95,
        extracted_data={
            "employee": "Andi Pratama",
            "equipment": "Laptop",
            "quantity": 1,
            "estimated_cost": "15,000,000",
            "justification": "Required for development work.",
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
            "Please request one laptop costing IDR 15,000,000 "
            "for development work."
        ),
        submission_key="approval-test-equipment-001",
    )

    result = request_service.submit_request(submission)

    assert result.status == "Pending Approval"

    return result.request_id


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


def get_approval_records(request_id):
    """Retrieve all approval records for a request."""
    with database.get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                approver_employee_id,
                decision,
                comments
            FROM approvals
            WHERE request_id = ?
            ORDER BY approval_id
            """,
            (request_id,),
        ).fetchall()

    return [dict(row) for row in rows]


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


def test_single_approver_can_approve_request(
    test_database,
    invoice_request,
):
    """An authorized Finance Approver should complete approval."""
    submission = ApprovalSubmission(
        approver_employee_id="EMP007",
        decision="approved",
        comments="Invoice verified.",
    )

    result = approval_service.submit_approval(
        invoice_request,
        submission,
    )

    assert result.status == "Approved"
    assert result.pending_approvers == []
    assert get_request_status(invoice_request) == "Approved"

    approvals = get_approval_records(invoice_request)

    assert len(approvals) == 1
    assert approvals[0]["approver_employee_id"] == "EMP007"
    assert approvals[0]["decision"] == "approved"
    assert approvals[0]["comments"] == "Invoice verified."

    assert get_audit_count(
        invoice_request,
        "approval_submitted",
    ) == 1


def test_unauthorized_role_cannot_approve(
    test_database,
    invoice_request,
):
    """A Manager cannot approve an invoice routed to Finance."""
    submission = ApprovalSubmission(
        approver_employee_id="EMP006",
        decision="approved",
    )

    with pytest.raises(
        approval_service.ApprovalNotAllowedError
    ):
        approval_service.submit_approval(
            invoice_request,
            submission,
        )

    assert get_request_status(invoice_request) == "Pending Approval"
    assert get_approval_records(invoice_request) == []


def test_employee_cannot_approve_own_request(
    test_database,
    invoice_request,
):
    """The request submitter cannot approve their own request."""
    submission = ApprovalSubmission(
        approver_employee_id="EMP001",
        decision="approved",
    )

    with pytest.raises(
        approval_service.ApprovalNotAllowedError
    ):
        approval_service.submit_approval(
            invoice_request,
            submission,
        )

    assert get_request_status(invoice_request) == "Pending Approval"
    assert get_approval_records(invoice_request) == []


def test_duplicate_employee_approval_is_rejected(
    test_database,
    invoice_request,
):
    """The same employee cannot submit two decisions."""
    submission = ApprovalSubmission(
        approver_employee_id="EMP007",
        decision="approved",
    )

    approval_service.submit_approval(
        invoice_request,
        submission,
    )

    with pytest.raises(
        approval_service.ApprovalWorkflowError
    ):
        approval_service.submit_approval(
            invoice_request,
            submission,
        )



def test_duplicate_role_approval_is_rejected(
    test_database,
    equipment_request,
):
    """Only one employee per required role may approve."""
    first_submission = ApprovalSubmission(
        approver_employee_id="EMP006",
        decision="approved",
    )

    second_submission = ApprovalSubmission(
        approver_employee_id="EMP009",
        decision="approved",
    )

    first_result = approval_service.submit_approval(
        equipment_request,
        first_submission,
    )

    # Finance approval is still pending, so the request remains open.
    assert first_result.status == "Pending Approval"
    assert first_result.pending_approvers == ["Finance Approver"]

    # A second Manager must not approve the same request.
    with pytest.raises(
        approval_service.DuplicateApprovalError
    ):
        approval_service.submit_approval(
            equipment_request,
            second_submission,
        )

    assert get_request_status(equipment_request) == "Pending Approval"
    assert len(get_approval_records(equipment_request)) == 1



def test_rejection_changes_request_status(
    test_database,
    invoice_request,
):
    """An authorized rejection should reject the request immediately."""
    submission = ApprovalSubmission(
        approver_employee_id="EMP007",
        decision="rejected",
        comments="Invoice information is incorrect.",
    )

    result = approval_service.submit_approval(
        invoice_request,
        submission,
    )

    assert result.status == "Rejected"
    assert get_request_status(invoice_request) == "Rejected"
    assert result.pending_approvers == []


def test_rejected_request_cannot_receive_more_approvals(
    test_database,
    invoice_request,
):
    """A rejected request must not accept further approval decisions."""
    approval_service.submit_approval(
        invoice_request,
        ApprovalSubmission(
            approver_employee_id="EMP007",
            decision="rejected",
        ),
    )

    with pytest.raises(
        approval_service.ApprovalWorkflowError
    ):
        approval_service.submit_approval(
            invoice_request,
            ApprovalSubmission(
                approver_employee_id="EMP007",
                decision="approved",
            ),
        )


def test_multiple_approvers_are_required(
    test_database,
    equipment_request,
):
    """Both Manager and Finance must approve expensive equipment."""
    manager_result = approval_service.submit_approval(
        equipment_request,
        ApprovalSubmission(
            approver_employee_id="EMP006",
            decision="approved",
        ),
    )

    assert manager_result.status == "Pending Approval"
    assert manager_result.pending_approvers == [
        "Finance Approver"
    ]

    assert get_request_status(equipment_request) == "Pending Approval"

    finance_result = approval_service.submit_approval(
        equipment_request,
        ApprovalSubmission(
            approver_employee_id="EMP007",
            decision="approved",
        ),
    )

    assert finance_result.status == "Approved"
    assert finance_result.pending_approvers == []
    assert get_request_status(equipment_request) == "Approved"

    assert len(get_approval_records(equipment_request)) == 2


def test_missing_request_is_rejected(
    test_database,
):
    """Approval must fail when the request does not exist."""
    with pytest.raises(
        approval_service.RequestNotFoundError
    ):
        approval_service.submit_approval(
            "nonexistent-request",
            ApprovalSubmission(
                approver_employee_id="EMP007",
                decision="approved",
            ),
        )


def test_inactive_approver_is_rejected(
    test_database,
    invoice_request,
):
    """Inactive employees cannot approve requests."""
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE employees
            SET is_active = 0
            WHERE employee_id = 'EMP007'
            """
        )

    with pytest.raises(
        Exception
    ):
        approval_service.submit_approval(
            invoice_request,
            ApprovalSubmission(
                approver_employee_id="EMP007",
                decision="approved",
            ),
        )

    assert get_approval_records(invoice_request) == []


def test_request_without_pending_approval_cannot_be_approved(
    test_database,
    invoice_request,
):
    """Only requests in Pending Approval may receive decisions."""
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE requests
            SET status = 'Completed'
            WHERE request_id = ?
            """,
            (invoice_request,),
        )

    with pytest.raises(
        approval_service.ApprovalWorkflowError
    ):
        approval_service.submit_approval(
            invoice_request,
            ApprovalSubmission(
                approver_employee_id="EMP007",
                decision="approved",
            ),
        )

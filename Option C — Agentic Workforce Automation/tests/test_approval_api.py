
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import requests as request_routes
from app.schemas.approval import ApprovalResponse
from app.services.approval_service import (
    RequestNotFoundError,
    ApprovalNotAllowedError,
    DuplicateApprovalError,
    ApprovalWorkflowError,
)
from app.services.employee_service import (
    EmployeeNotFoundError,
    InactiveEmployeeError,
)


client = TestClient(app)


def test_submit_approval_success(monkeypatch):
    """An authorized approval should return the updated request status."""
    def mock_submit_approval(request_id, submission):
        assert request_id == "test-request-001"
        assert submission.approver_employee_id == "EMP007"
        assert submission.decision == "approved"

        return ApprovalResponse(
            request_id=request_id,
            approver_employee_id="EMP007",
            decision="approved",
            status="Approved",
            message="Request approved successfully.",
            pending_approvers=[],
        )

    monkeypatch.setattr(
        request_routes,
        "submit_approval",
        mock_submit_approval,
    )

    response = client.post(
        "/api/v1/requests/test-request-001/approvals",
        json={
            "approver_employee_id": "EMP007",
            "decision": "approved",
            "comments": "Invoice verified.",
        },
    )

    assert response.status_code == 200
    assert response.json()["request_id"] == "test-request-001"
    assert response.json()["approver_employee_id"] == "EMP007"
    assert response.json()["decision"] == "approved"
    assert response.json()["status"] == "Approved"
    assert response.json()["pending_approvers"] == []


def test_submit_rejection_success(monkeypatch):
    """An authorized rejection should return Rejected status."""
    def mock_submit_approval(request_id, submission):
        return ApprovalResponse(
            request_id=request_id,
            approver_employee_id=submission.approver_employee_id,
            decision="rejected",
            status="Rejected",
            message="Request rejected.",
            pending_approvers=[],
        )

    monkeypatch.setattr(
        request_routes,
        "submit_approval",
        mock_submit_approval,
    )

    response = client.post(
        "/api/v1/requests/test-request-002/approvals",
        json={
            "approver_employee_id": "EMP007",
            "decision": "rejected",
            "comments": "Invoice information is incorrect.",
        },
    )

    assert response.status_code == 200
    assert response.json()["decision"] == "rejected"
    assert response.json()["status"] == "Rejected"


def test_submit_approval_request_not_found(monkeypatch):
    """A nonexistent request should return HTTP 404."""
    def mock_submit_approval(request_id, submission):
        raise RequestNotFoundError(
            f"Request '{request_id}' was not found."
        )

    monkeypatch.setattr(
        request_routes,
        "submit_approval",
        mock_submit_approval,
    )

    response = client.post(
        "/api/v1/requests/nonexistent/approvals",
        json={
            "approver_employee_id": "EMP007",
            "decision": "approved",
        },
    )

    assert response.status_code == 404


def test_submit_approval_employee_not_found(monkeypatch):
    """An unknown approver employee should return HTTP 404."""
    def mock_submit_approval(request_id, submission):
        raise EmployeeNotFoundError(
            "Employee 'EMP999' was not found."
        )

    monkeypatch.setattr(
        request_routes,
        "submit_approval",
        mock_submit_approval,
    )

    response = client.post(
        "/api/v1/requests/test-request-003/approvals",
        json={
            "approver_employee_id": "EMP999",
            "decision": "approved",
        },
    )

    assert response.status_code == 404


def test_submit_approval_inactive_employee(monkeypatch):
    """An inactive approver should return HTTP 403."""
    def mock_submit_approval(request_id, submission):
        raise InactiveEmployeeError(
            "Employee 'EMP007' is inactive."
        )

    monkeypatch.setattr(
        request_routes,
        "submit_approval",
        mock_submit_approval,
    )

    response = client.post(
        "/api/v1/requests/test-request-004/approvals",
        json={
            "approver_employee_id": "EMP007",
            "decision": "approved",
        },
    )

    assert response.status_code == 403


def test_submit_approval_unauthorized_role(monkeypatch):
    """An employee without the required role should return HTTP 403."""
    def mock_submit_approval(request_id, submission):
        raise ApprovalNotAllowedError(
            "Employee is not authorized to approve this request."
        )

    monkeypatch.setattr(
        request_routes,
        "submit_approval",
        mock_submit_approval,
    )

    response = client.post(
        "/api/v1/requests/test-request-005/approvals",
        json={
            "approver_employee_id": "EMP006",
            "decision": "approved",
        },
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "exception",
    [
        DuplicateApprovalError("Approval already exists."),
        ApprovalWorkflowError(
            "This request is not waiting for approval."
        ),
    ],
)
def test_submit_approval_conflict(monkeypatch, exception):
    """Duplicate or invalid workflow decisions should return HTTP 409."""
    def mock_submit_approval(request_id, submission):
        raise exception

    monkeypatch.setattr(
        request_routes,
        "submit_approval",
        mock_submit_approval,
    )

    response = client.post(
        "/api/v1/requests/test-request-006/approvals",
        json={
            "approver_employee_id": "EMP007",
            "decision": "approved",
        },
    )

    assert response.status_code == 409


def test_submit_approval_invalid_decision():
    """Only approved and rejected decisions should be accepted."""
    response = client.post(
        "/api/v1/requests/test-request-007/approvals",
        json={
            "approver_employee_id": "EMP007",
            "decision": "pending",
        },
    )

    assert response.status_code == 422


def test_submit_approval_missing_fields():
    """Required approval fields must be provided."""
    response = client.post(
        "/api/v1/requests/test-request-008/approvals",
        json={},
    )

    assert response.status_code == 422


def test_submit_approval_invalid_employee_id():
    """A blank approver employee ID should be rejected."""
    response = client.post(
        "/api/v1/requests/test-request-009/approvals",
        json={
            "approver_employee_id": "   ",
            "decision": "approved",
        },
    )

    assert response.status_code == 422


import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import requests as request_routes
from app.services.audit_service import (
    AuditRequestNotFoundError,
    InvalidAuditDataError,
)
from app.services.request_query_service import (
    RequestQueryNotFoundError,
    InvalidRequestDataError,
)


client = TestClient(app)


@pytest.fixture
def request_details():
    return {
        "request_id": "REQ-API-001",
        "submission_key": "SUBMISSION-001",
        "employee_id": "EMP001",
        "employee_name": "Andi Pratama",
        "description": "Please process an invoice payment.",
        "document_ref": None,
        "category": "invoice_payment",
        "extracted_data": {
            "vendor": "ABC Supplies",
            "invoice_number": "INV-001",
            "amount": "12500000",
            "currency": "IDR",
        },
        "validation": {
            "is_valid": True,
            "missing_fields": [],
            "errors": [],
            "message": "Request data is valid.",
        },
        "required_approvers": ["Finance Approver"],
        "status": "Approved",
        "created_at": "2026-12-31T00:00:00+00:00",
        "updated_at": "2026-12-31T01:00:00+00:00",
    }


@pytest.fixture
def execution_details():
    return {
        "execution_id": 1,
        "request_id": "REQ-API-001",
        "action_type": "invoice_payment",
        "idempotency_key": "IDEMPOTENCY-001",
        "status": "succeeded",
        "attempt_count": 1,
        "tool_response": {
            "success": True,
            "outcome": "succeeded",
        },
        "created_at": "2026-12-31T01:00:00+00:00",
        "updated_at": "2026-12-31T01:01:00+00:00",
    }


def test_get_request_details_success(
    monkeypatch,
    request_details,
):
    """Request detail endpoint should return stored request data."""
    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        lambda request_id: request_details,
    )

    response = client.get(
        "/api/v1/requests/REQ-API-001"
    )

    assert response.status_code == 200
    assert response.json()["request_id"] == "REQ-API-001"
    assert response.json()["status"] == "Approved"
    assert response.json()["employee_name"] == "Andi Pratama"


def test_get_request_details_not_found(monkeypatch):
    """A missing request should return HTTP 404."""

    def mock_get_request_details(request_id):
        raise RequestQueryNotFoundError(
            f"Request '{request_id}' was not found."
        )

    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        mock_get_request_details,
    )

    response = client.get(
        "/api/v1/requests/REQ-NOT-FOUND"
    )

    assert response.status_code == 404


def test_get_request_details_invalid_data(monkeypatch):
    """Invalid stored request data should return HTTP 500."""

    def mock_get_request_details(request_id):
        raise InvalidRequestDataError(
            "Internal JSON parsing error."
        )

    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        mock_get_request_details,
    )

    response = client.get(
        "/api/v1/requests/REQ-API-001"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Stored request data could not be processed."
    )


def test_get_execution_details_success(
    monkeypatch,
    execution_details,
):
    """Execution endpoint should return the persisted execution."""
    monkeypatch.setattr(
        request_routes,
        "get_execution_details",
        lambda request_id: execution_details,
    )

    response = client.get(
        "/api/v1/requests/REQ-API-001/execution"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "succeeded"
    assert response.json()["attempt_count"] == 1


def test_get_execution_details_not_found(monkeypatch):
    """Missing execution should return HTTP 404."""

    def mock_get_execution_details(request_id):
        raise RequestQueryNotFoundError(
            f"No execution record was found for request '{request_id}'."
        )

    monkeypatch.setattr(
        request_routes,
        "get_execution_details",
        mock_get_execution_details,
    )

    response = client.get(
        "/api/v1/requests/REQ-API-001/execution"
    )

    assert response.status_code == 404


def test_get_execution_details_invalid_data(monkeypatch):
    """Invalid stored execution data should return HTTP 500."""

    def mock_get_execution_details(request_id):
        raise InvalidRequestDataError(
            "Internal JSON parsing error."
        )

    monkeypatch.setattr(
        request_routes,
        "get_execution_details",
        mock_get_execution_details,
    )

    response = client.get(
        "/api/v1/requests/REQ-API-001/execution"
    )

    assert response.status_code == 500


def test_get_request_audit_success(monkeypatch):
    """Audit endpoint should return paginated audit history."""
    audit_history = [
        {
            "audit_id": 1,
            "event_id": "EVENT-001",
            "request_id": "REQ-API-001",
            "actor_employee_id": "EMP001",
            "action": "request_submitted",
            "details": {"status": "Submitted"},
            "created_at": "2026-12-31T00:00:00+00:00",
        }
    ]

    def mock_get_audit_history(request_id, limit, offset):
        assert request_id == "REQ-API-001"
        assert limit == 20
        assert offset == 0
        return audit_history

    monkeypatch.setattr(
        request_routes,
        "get_request_audit_history",
        mock_get_audit_history,
    )

    response = client.get(
        "/api/v1/requests/REQ-API-001/audit",
        params={"limit": 20, "offset": 0},
    )

    assert response.status_code == 200
    assert response.json()["request_id"] == "REQ-API-001"
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["action"] == "request_submitted"


def test_get_request_audit_not_found(monkeypatch):
    """A missing request should return HTTP 404."""

    def mock_get_audit_history(request_id, limit, offset):
        raise AuditRequestNotFoundError(
            f"Request '{request_id}' was not found."
        )

    monkeypatch.setattr(
        request_routes,
        "get_request_audit_history",
        mock_get_audit_history,
    )

    response = client.get(
        "/api/v1/requests/REQ-NOT-FOUND/audit"
    )

    assert response.status_code == 404


def test_get_request_audit_invalid_data(monkeypatch):
    """Invalid audit data should return HTTP 500."""

    def mock_get_audit_history(request_id, limit, offset):
        raise InvalidAuditDataError(
            "Internal audit JSON parsing error."
        )

    monkeypatch.setattr(
        request_routes,
        "get_request_audit_history",
        mock_get_audit_history,
    )

    response = client.get(
        "/api/v1/requests/REQ-API-001/audit"
    )

    assert response.status_code == 500


@pytest.mark.parametrize(
    ("limit", "offset"),
    [
        (0, 0),
        (101, 0),
        (10, -1),
    ],
)
def test_get_request_audit_invalid_pagination(limit, offset):
    """Invalid pagination parameters should return HTTP 422."""
    response = client.get(
        "/api/v1/requests/REQ-API-001/audit",
        params={
            "limit": limit,
            "offset": offset,
        },
    )

    assert response.status_code == 422

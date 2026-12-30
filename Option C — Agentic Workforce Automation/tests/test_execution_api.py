
import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import requests as request_routes
from app.services.request_query_service import (
    RequestQueryNotFoundError,
    InvalidRequestDataError,
)
from app.services.execution_service import (
    ExecutionError,
    ExecutionNotAllowedError,
    ExecutionAlreadyInProgressError,
    ExecutionReconciliationRequiredError,
    ExecutionConflictError,
)


client = TestClient(app)


@pytest.fixture
def approved_request():
    return {
        "request_id": "REQ-EXEC-API-001",
        "employee_id": "EMP001",
        "status": "Approved",
    }


def test_execute_request_success(
    monkeypatch,
    approved_request,
):
    """An eligible request should return its execution result."""
    execution_result = {
        "request_id": "REQ-EXEC-API-001",
        "status": "Completed",
        "execution_status": "succeeded",
        "already_processed": False,
    }

    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        lambda request_id: approved_request,
    )

    def mock_execute_request(request_id):
        assert request_id == "REQ-EXEC-API-001"
        return execution_result

    monkeypatch.setattr(
        request_routes,
        "execute_request",
        mock_execute_request,
    )

    response = client.post(
        "/api/v1/requests/REQ-EXEC-API-001/execute"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Completed"
    assert response.json()["execution_status"] == "succeeded"


def test_execute_request_not_found(monkeypatch):
    """A missing request should return HTTP 404."""

    def mock_get_request_details(request_id):
        raise RequestQueryNotFoundError(
            f"Request '{request_id}' was not found."
        )

    def unexpected_execution_call(request_id):
        pytest.fail(
            "Execution service must not be called for a missing request."
        )

    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        mock_get_request_details,
    )

    monkeypatch.setattr(
        request_routes,
        "execute_request",
        unexpected_execution_call,
    )

    response = client.post(
        "/api/v1/requests/REQ-NOT-FOUND/execute"
    )

    assert response.status_code == 404


def test_execute_request_invalid_stored_data(monkeypatch):
    """Invalid stored request data should return HTTP 500."""

    def mock_get_request_details(request_id):
        raise InvalidRequestDataError(
            "Invalid stored JSON."
        )

    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        mock_get_request_details,
    )

    response = client.post(
        "/api/v1/requests/REQ-EXEC-API-001/execute"
    )

    assert response.status_code == 500


@pytest.mark.parametrize(
    "execution_exception",
    [
        ExecutionNotAllowedError("Request is not approved."),
        ExecutionAlreadyInProgressError("Execution is pending."),
        ExecutionReconciliationRequiredError(
            "Execution outcome requires reconciliation."
        ),
        ExecutionConflictError("Execution state conflict."),
    ],
)
def test_execute_request_conflict(
    monkeypatch,
    approved_request,
    execution_exception,
):
    """Execution state conflicts should return HTTP 409."""
    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        lambda request_id: approved_request,
    )

    def mock_execute_request(request_id):
        raise execution_exception

    monkeypatch.setattr(
        request_routes,
        "execute_request",
        mock_execute_request,
    )

    response = client.post(
        "/api/v1/requests/REQ-EXEC-API-001/execute"
    )

    assert response.status_code == 409


def test_execute_request_integration_failure(
    monkeypatch,
    approved_request,
):
    """A known integration failure should return HTTP 502."""
    monkeypatch.setattr(
        request_routes,
        "get_request_details",
        lambda request_id: approved_request,
    )

    def mock_execute_request(request_id):
        raise ExecutionError("Integration failed.")

    monkeypatch.setattr(
        request_routes,
        "execute_request",
        mock_execute_request,
    )

    response = client.post(
        "/api/v1/requests/REQ-EXEC-API-001/execute"
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "The operational integration could not complete the request."
    )


from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import requests as request_routes
from app.schemas.request import RequestSubmissionResponse
from app.services.employee_service import (
    EmployeeNotFoundError,
    InactiveEmployeeError,
)
from app.services.request_service import SubmissionConflictError


client = TestClient(app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["application"] == "OpsFlow AI"


def test_create_request_success(monkeypatch):
    def mock_submit_request(submission):
        assert submission.employee_id == "EMP001"

        return RequestSubmissionResponse(
            request_id="test-request-001",
            employee_id="EMP001",
            status="Pending Approval",
            message="Request submitted successfully.",
        )

    monkeypatch.setattr(
        request_routes,
        "submit_request",
        mock_submit_request,
    )

    response = client.post(
        "/api/v1/requests",
        json={
            "employee_id": "EMP001",
            "description": "Please pay invoice INV-001.",
            "submission_key": "test-key-001",
        },
    )

    assert response.status_code == 201
    assert response.json()["request_id"] == "test-request-001"
    assert response.json()["status"] == "Pending Approval"


def test_create_request_employee_not_found(monkeypatch):
    def mock_submit_request(submission):
        raise EmployeeNotFoundError("Employee 'EMP999' was not found.")

    monkeypatch.setattr(
        request_routes,
        "submit_request",
        mock_submit_request,
    )

    response = client.post(
        "/api/v1/requests",
        json={
            "employee_id": "EMP999",
            "description": "Please pay invoice INV-001.",
        },
    )

    assert response.status_code == 404


def test_create_request_inactive_employee(monkeypatch):
    def mock_submit_request(submission):
        raise InactiveEmployeeError("Employee 'EMP001' is inactive.")

    monkeypatch.setattr(
        request_routes,
        "submit_request",
        mock_submit_request,
    )

    response = client.post(
        "/api/v1/requests",
        json={
            "employee_id": "EMP001",
            "description": "Please pay invoice INV-001.",
        },
    )

    assert response.status_code == 403


def test_create_request_submission_conflict(monkeypatch):
    def mock_submit_request(submission):
        raise SubmissionConflictError(
            "Submission key has already been used for different request data."
        )

    monkeypatch.setattr(
        request_routes,
        "submit_request",
        mock_submit_request,
    )

    response = client.post(
        "/api/v1/requests",
        json={
            "employee_id": "EMP001",
            "description": "Please pay invoice INV-002.",
            "submission_key": "existing-key",
        },
    )

    assert response.status_code == 409


def test_create_request_invalid_payload():
    response = client.post(
        "/api/v1/requests",
        json={
            "employee_id": "EMP001",
            "description": "Short",
        },
    )

    assert response.status_code == 422


def test_create_request_empty_payload():
    response = client.post(
        "/api/v1/requests",
        json={},
    )

    assert response.status_code == 422

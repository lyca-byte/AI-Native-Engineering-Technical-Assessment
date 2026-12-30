
import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import requests as request_routes
from app.services.request_list_service import (
    InvalidRequestListParametersError,
)


client = TestClient(app)


@pytest.fixture
def request_list_result():
    return {
        "items": [
            {
                "request_id": "REQ-001",
                "employee_id": "EMP001",
                "employee_name": "Andi Pratama",
                "description": "Please process an invoice payment.",
                "category": "invoice_payment",
                "status": "Pending Approval",
                "created_at": "2026-12-31T01:00:00+00:00",
                "updated_at": "2026-12-31T01:00:00+00:00",
            }
        ],
        "total": 1,
        "limit": 20,
        "offset": 0,
    }


def test_get_requests_success(monkeypatch, request_list_result):
    """The endpoint should return a paginated request list."""
    monkeypatch.setattr(
        request_routes,
        "list_requests",
        lambda **kwargs: request_list_result,
    )

    response = client.get("/api/v1/requests")

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["request_id"] == "REQ-001"


def test_get_requests_passes_filters(monkeypatch, request_list_result):
    """Query parameters should be passed to the service."""
    def mock_list_requests(
        limit,
        offset,
        status,
        employee_id,
    ):
        assert limit == 10
        assert offset == 5
        assert status == "Pending Approval"
        assert employee_id == "EMP001"

        return request_list_result

    monkeypatch.setattr(
        request_routes,
        "list_requests",
        mock_list_requests,
    )

    response = client.get(
        "/api/v1/requests",
        params={
            "status": "Pending Approval",
            "employee_id": "EMP001",
            "limit": 10,
            "offset": 5,
        },
    )

    assert response.status_code == 200


def test_get_requests_empty_result(monkeypatch):
    """An empty result should return HTTP 200 with no items."""
    monkeypatch.setattr(
        request_routes,
        "list_requests",
        lambda **kwargs: {
            "items": [],
            "total": 0,
            "limit": 20,
            "offset": 0,
        },
    )

    response = client.get("/api/v1/requests")

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_get_requests_invalid_service_parameters(monkeypatch):
    """Invalid service parameters should return HTTP 422."""
    def mock_list_requests(**kwargs):
        raise InvalidRequestListParametersError(
            "Unsupported request status."
        )

    monkeypatch.setattr(
        request_routes,
        "list_requests",
        mock_list_requests,
    )

    response = client.get(
        "/api/v1/requests",
        params={"status": "Unknown"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
    ],
)
def test_get_requests_invalid_pagination(params):
    """Invalid pagination query parameters should return HTTP 422."""
    response = client.get(
        "/api/v1/requests",
        params=params,
    )

    assert response.status_code == 422


def test_get_requests_default_pagination(monkeypatch):
    """Default pagination values should be applied."""
    def mock_list_requests(**kwargs):
        assert kwargs["limit"] == 20
        assert kwargs["offset"] == 0
        assert kwargs["status"] is None
        assert kwargs["employee_id"] is None

        return {
            "items": [],
            "total": 0,
            "limit": 20,
            "offset": 0,
        }

    monkeypatch.setattr(
        request_routes,
        "list_requests",
        mock_list_requests,
    )

    response = client.get("/api/v1/requests")

    assert response.status_code == 200


import pytest

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes.reviews import router
from app.api.review_api_service import ReviewAPIService
from app.core import auth
from app.database.connection import get_db
from app.schemas.review import ReviewResponse


@pytest.fixture
def client(monkeypatch):
    """Create an isolated authenticated FastAPI application."""

    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "test_analyst",
    )

    app = FastAPI()

    app.add_middleware(
        SessionMiddleware,
        secret_key="test-session-secret-key-for-route-tests",
        session_cookie=auth.settings.SESSION_COOKIE_NAME,
        max_age=auth.settings.SESSION_MAX_AGE_SECONDS,
        same_site="lax",
        https_only=False,
    )

    app.include_router(router)

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db

    @app.get("/test-session")
    def create_test_session(request: Request):
        """Create an authenticated session for route tests."""

        request.session["analyst_username"] = "test_analyst"
        request.session["csrf_token"] = "test-csrf-token"

        return {"status": "authenticated"}

    test_client = TestClient(
        app,
        headers={"X-CSRF-Token": "test-csrf-token"},
    )

    session_response = test_client.get("/test-session")
    assert session_response.status_code == 200

    return test_client


def make_review_response(
    outcome="confirmed_fraud",
    analyst_note="Suspicious activity identified.",
):
    """Create a valid review response for mocked service results."""

    return ReviewResponse(
        review_id="REVIEW0001",
        customer_id="TEST0001",
        outcome=outcome,
        analyst_note=analyst_note,
        review_timestamp="2026-12-30T08:00:00+00:00",
    )


def test_create_customer_review_success(
    client,
    monkeypatch,
):
    """A valid review should return HTTP 201."""

    expected_response = make_review_response()

    def mock_create_review(db, customer_id, request):
        assert customer_id == "TEST0001"
        assert request.outcome == "confirmed_fraud"
        assert request.analyst_note == (
            "Suspicious activity identified."
        )

        return expected_response

    monkeypatch.setattr(
        ReviewAPIService,
        "create_review",
        mock_create_review,
    )

    response = client.post(
        "/api/customers/TEST0001/reviews",
        json={
            "outcome": "confirmed_fraud",
            "analyst_note": "Suspicious activity identified.",
        },
    )

    assert response.status_code == 201
    assert response.json()["review_id"] == "REVIEW0001"
    assert response.json()["customer_id"] == "TEST0001"
    assert response.json()["outcome"] == "confirmed_fraud"


@pytest.mark.parametrize(
    "outcome",
    [
        "confirmed_fraud",
        "confirmed_legitimate",
        "inconclusive",
    ],
)
def test_create_customer_review_supported_outcomes(
    client,
    monkeypatch,
    outcome,
):
    """All three supported investigation outcomes should be accepted."""

    expected_response = make_review_response(
        outcome=outcome,
        analyst_note=None,
    )

    monkeypatch.setattr(
        ReviewAPIService,
        "create_review",
        lambda db, customer_id, request: expected_response,
    )

    response = client.post(
        "/api/customers/TEST0001/reviews",
        json={"outcome": outcome},
    )

    assert response.status_code == 201
    assert response.json()["outcome"] == outcome
    assert response.json()["analyst_note"] is None


def test_create_customer_review_customer_not_found(
    client,
    monkeypatch,
):
    """An unknown customer should return HTTP 404."""

    monkeypatch.setattr(
        ReviewAPIService,
        "create_review",
        lambda db, customer_id, request: None,
    )

    response = client.post(
        "/api/customers/UNKNOWN999/reviews",
        json={
            "outcome": "confirmed_legitimate",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Customer 'UNKNOWN999' not found."
    )


def test_create_customer_review_invalid_outcome(
    client,
):
    """An unsupported outcome should return HTTP 422."""

    response = client.post(
        "/api/customers/TEST0001/reviews",
        json={
            "outcome": "maybe_fraud",
        },
    )

    assert response.status_code == 422


def test_create_customer_review_missing_outcome(
    client,
):
    """The outcome field is required."""

    response = client.post(
        "/api/customers/TEST0001/reviews",
        json={
            "analyst_note": "Investigation note.",
        },
    )

    assert response.status_code == 422

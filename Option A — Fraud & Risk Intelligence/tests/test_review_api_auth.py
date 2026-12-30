
import base64
import json
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from app.api.review_api_service import ReviewAPIService
from app.core import auth
from app.core.config import settings
from app.database.connection import get_db
from app.main import app
from app.schemas.review import ReviewResponse


def create_authenticated_session_cookie(
    username: str,
    csrf_token: str,
) -> str:
    """Create a signed session cookie for authentication tests."""

    session_data = {
        "analyst_username": username,
        "csrf_token": csrf_token,
    }

    encoded_session = base64.b64encode(
        json.dumps(session_data).encode("utf-8")
    )

    signer = TimestampSigner(settings.SECRET_KEY)

    return signer.sign(encoded_session).decode("utf-8")


@pytest.fixture
def client():
    """Create a TestClient without automatically following redirects."""

    with TestClient(app, follow_redirects=False) as test_client:
        yield test_client


@pytest.fixture
def authenticated_client(client, monkeypatch):
    """Configure a client with a valid analyst session."""

    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "test_analyst",
    )

    assert settings.SECRET_KEY, "Session secret key is not configured."

    csrf_token = "valid-test-csrf-token"

    client.cookies.set(
        settings.SESSION_COOKIE_NAME,
        create_authenticated_session_cookie(
            username="test_analyst",
            csrf_token=csrf_token,
        ),
    )

    return client, csrf_token


@pytest.fixture
def override_database():
    """Prevent authentication tests from accessing the real database."""

    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db

    yield

    app.dependency_overrides.pop(get_db, None)


def test_review_api_rejects_unauthenticated_request(client):
    response = client.post(
        "/api/customers/CUST0001/reviews",
        json={
            "outcome": "confirmed_fraud",
            "analyst_note": "Test investigation note.",
        },
        headers={
            "X-CSRF-Token": "test-token",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_review_api_rejects_missing_csrf_token(
    authenticated_client,
):
    client, _ = authenticated_client

    response = client.post(
        "/api/customers/CUST0001/reviews",
        json={
            "outcome": "confirmed_fraud",
            "analyst_note": "Test investigation note.",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid or missing CSRF token."


def test_review_api_rejects_invalid_csrf_token(
    authenticated_client,
):
    client, _ = authenticated_client

    response = client.post(
        "/api/customers/CUST0001/reviews",
        json={
            "outcome": "confirmed_fraud",
            "analyst_note": "Test investigation note.",
        },
        headers={
            "X-CSRF-Token": "invalid-csrf-token",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Invalid or missing CSRF token."


def test_review_api_allows_authenticated_request_with_valid_csrf(
    authenticated_client,
    override_database,
    monkeypatch,
):
    client, csrf_token = authenticated_client

    expected_response = ReviewResponse(
        review_id="REVIEW_TEST_001",
        customer_id="CUST0001",
        outcome="confirmed_fraud",  
        analyst_note="Test investigation note.",
        review_timestamp=datetime.now(timezone.utc),
)

    def mock_create_review(db, customer_id, request):
        assert db is None
        assert customer_id == "CUST0001"
        assert request.outcome == "confirmed_fraud"
        assert request.analyst_note == "Test investigation note."

        return expected_response

    monkeypatch.setattr(
        ReviewAPIService,
        "create_review",
        staticmethod(mock_create_review),
    )

    response = client.post(
        "/api/customers/CUST0001/reviews",
        json={
            "outcome": "confirmed_fraud",
            "analyst_note": "Test investigation note.",
        },
        headers={
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 201
    assert response.json()["review_id"] == "REVIEW_TEST_001"
    assert response.json()["customer_id"] == "CUST0001"
    assert response.json()["analyst_note"] == "Test investigation note."


def test_review_api_returns_404_when_customer_does_not_exist(
    authenticated_client,
    override_database,
    monkeypatch,
):
    client, csrf_token = authenticated_client

    monkeypatch.setattr(
        ReviewAPIService,
        "create_review",
        staticmethod(lambda db, customer_id, request: None),
    )

    response = client.post(
        "/api/customers/CUST9999/reviews",
        json={
            "outcome": "confirmed_legitimate",
            "analyst_note": "Customer does not exist.",
        },
        headers={
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer 'CUST9999' not found."


def test_review_api_rejects_invalid_outcome(
    authenticated_client,
):
    """An unsupported review outcome should return HTTP 422."""

    client, csrf_token = authenticated_client

    response = client.post(
        "/api/customers/CUST0001/reviews",
        json={
            "outcome": "maybe_fraud",
            "analyst_note": "Test investigation note.",
        },
        headers={
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 422


def test_review_api_rejects_analyst_note_exceeding_maximum_length(
    authenticated_client,
):
    """An analyst note exceeding 1000 characters should return HTTP 422."""

    client, csrf_token = authenticated_client

    response = client.post(
        "/api/customers/CUST0001/reviews",
        json={
            "outcome": "confirmed_fraud",
            "analyst_note": "A" * 1001,
        },
        headers={
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 422


def test_review_api_normalizes_analyst_note_before_service_call(
    authenticated_client,
    override_database,
    monkeypatch,
):
    """The API should normalize analyst notes before calling the service."""

    client, csrf_token = authenticated_client

    expected_response = ReviewResponse(
        review_id="REVIEW_TEST_002",
        customer_id="CUST0001",
        outcome="confirmed_fraud",
        analyst_note="Test investigation note.",
        review_timestamp=datetime.now(timezone.utc),
    )

    def mock_create_review(db, customer_id, request):
        assert db is None
        assert customer_id == "CUST0001"
        assert request.analyst_note == "Test investigation note."

        return expected_response

    monkeypatch.setattr(
        ReviewAPIService,
        "create_review",
        staticmethod(mock_create_review),
    )

    response = client.post(
        "/api/customers/CUST0001/reviews",
        json={
            "outcome": "confirmed_fraud",
            "analyst_note": "  Test investigation note.  ",
        },
        headers={
            "X-CSRF-Token": csrf_token,
        },
    )

    assert response.status_code == 201
    assert response.json()["analyst_note"] == "Test investigation note."

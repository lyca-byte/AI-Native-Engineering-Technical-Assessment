
import base64
import json

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from app.api.customer_api_service import CustomerAPIService
from app.core import auth
from app.core.config import settings
from app.database.connection import get_db
from app.main import app


def create_authenticated_session_cookie(username: str) -> str:
    """
    Create a valid signed session cookie using Starlette's signing format.
    """

    session_data = {
        "analyst_username": username,
        "csrf_token": "test-csrf-token",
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


def test_customer_list_rejects_unauthenticated_request(client):
    response = client.get("/api/customers")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_customer_detail_rejects_unauthenticated_request(client):
    response = client.get("/api/customers/CUST0001")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_customer_detail_allows_authenticated_analyst(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "test_analyst",
    )

    assert settings.SECRET_KEY, "Session secret key is not configured."

    client.cookies.set(
        settings.SESSION_COOKIE_NAME,
        create_authenticated_session_cookie("test_analyst"),
    )

    def override_get_db():
        yield None

    monkeypatch.setattr(
        CustomerAPIService,
        "get_customer_detail",
        lambda db, customer_id: None,
    )

    app.dependency_overrides[get_db] = override_get_db

    try:
        response = client.get("/api/customers/CUST0001")
    finally:
        app.dependency_overrides.pop(get_db, None)

    # A 404 means authentication succeeded and the service was reached.
    # The mocked service deliberately returns None.
    assert response.status_code == 404
    assert response.json()["detail"] == "Customer 'CUST0001' not found."

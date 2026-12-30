
import re

import pytest
from fastapi.testclient import TestClient

from app.core import auth
from app.core.security import hash_password
from app.main import app


@pytest.fixture
def configured_auth(monkeypatch):
    """
    Configure temporary analyst credentials for route tests.
    """

    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "test_analyst",
    )

    monkeypatch.setattr(
        auth.settings,
        "ANALYST_PASSWORD_HASH",
        hash_password("TestPassword123!"),
    )


@pytest.fixture
def client():
    """
    Create a TestClient without automatically following redirects.
    """

    return TestClient(app, follow_redirects=False)


def extract_csrf_token(response):
    """
    Extract the CSRF token from the hidden login form input.
    """

    match = re.search(
        r'name="csrf_token"\s+value="([^"]+)"',
        response.text,
    )

    assert match is not None, "CSRF token was not found in login page."

    return match.group(1)


def test_login_page_returns_successful_response(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert "Analyst Login" in response.text
    assert "csrf_token" in response.text
    assert response.headers["cache-control"] == "no-store"


def test_successful_login_establishes_session(client, configured_auth):
    login_page = client.get("/login")
    csrf_token = extract_csrf_token(login_page)

    response = client.post(
        "/login",
        data={
            "username": "test_analyst",
            "password": "TestPassword123!",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"

    dashboard_response = client.get("/login")

    assert dashboard_response.status_code == 303
    assert dashboard_response.headers["location"] == "/dashboard"


def test_login_rejects_invalid_credentials(client, configured_auth):
    login_page = client.get("/login")
    csrf_token = extract_csrf_token(login_page)

    response = client.post(
        "/login",
        data={
            "username": "wrong_user",
            "password": "wrong_password",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 200
    assert "Invalid username or password." in response.text


def test_login_rejects_invalid_csrf_token(client, configured_auth):
    response = client.post(
        "/login",
        data={
            "username": "test_analyst",
            "password": "TestPassword123!",
            "csrf_token": "invalid-token",
        },
    )

    assert response.status_code == 403


def test_login_rejects_missing_csrf_token(client, configured_auth):
    response = client.post(
        "/login",
        data={
            "username": "test_analyst",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 422


def test_logout_rejects_unauthenticated_request(client):
    response = client.post(
        "/logout",
        data={
            "csrf_token": "sample-token",
        },
    )

    assert response.status_code == 401


def test_successful_logout_clears_session(client, configured_auth):
    # First, log in with valid credentials.
    login_page = client.get("/login")
    csrf_token = extract_csrf_token(login_page)

    login_response = client.post(
        "/login",
        data={
            "username": "test_analyst",
            "password": "TestPassword123!",
            "csrf_token": csrf_token,
        },
    )

    assert login_response.status_code == 303
    assert login_response.headers["location"] == "/dashboard"

    # Retrieve the authenticated session's CSRF token.
    dashboard_response = client.get("/dashboard")
    csrf_token_match = re.search(
        r'name="csrf_token"\s+value="([^"]+)"',
        dashboard_response.text,
    )

    assert csrf_token_match is not None
    logout_csrf_token = csrf_token_match.group(1)

    # Submit the logout request.
    logout_response = client.post(
        "/logout",
        data={
            "csrf_token": logout_csrf_token,
        },
    )

    assert logout_response.status_code == 303
    assert logout_response.headers["location"] == "/login"

    # Verify the session is no longer authenticated.
    login_after_logout = client.get("/login")

    assert login_after_logout.status_code == 200
    assert "Analyst Login" in login_after_logout.text


def test_dashboard_redirects_unauthenticated_user(client):
    response = client.get("/dashboard")

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_customer_detail_redirects_unauthenticated_user(client):
    response = client.get("/customers/CUST0001")

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


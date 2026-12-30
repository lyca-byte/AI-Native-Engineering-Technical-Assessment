
import pytest

from fastapi import HTTPException
from starlette.requests import Request

from app.core import auth


def create_request():
    """
    Create a minimal Starlette Request with an in-memory session.
    """

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [],
        "session": {},
    }

    return Request(scope)


def test_analyst_is_authenticated(monkeypatch):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "analyst",
    )

    request = create_request()
    request.session["analyst_username"] = "analyst"

    assert auth.is_analyst_authenticated(request) is True


def test_analyst_is_not_authenticated_without_session(monkeypatch):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "analyst",
    )

    request = create_request()

    assert auth.is_analyst_authenticated(request) is False


def test_analyst_is_not_authenticated_with_wrong_username(monkeypatch):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "analyst",
    )

    request = create_request()
    request.session["analyst_username"] = "another_user"

    assert auth.is_analyst_authenticated(request) is False


def test_require_analyst_returns_username(monkeypatch):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "analyst",
    )

    request = create_request()
    request.session["analyst_username"] = "analyst"

    assert auth.require_analyst(request) == "analyst"


def test_require_analyst_rejects_unauthenticated_request(monkeypatch):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "analyst",
    )

    request = create_request()

    with pytest.raises(HTTPException) as exc_info:
        auth.require_analyst(request)

    assert exc_info.value.status_code == 401


def test_create_csrf_token_generates_and_reuses_token():
    request = create_request()

    first_token = auth.create_csrf_token(request)
    second_token = auth.create_csrf_token(request)

    assert first_token
    assert len(first_token) > 20
    assert first_token == second_token


def test_validate_csrf_token_accepts_valid_token():
    request = create_request()
    token = auth.create_csrf_token(request)

    auth.validate_csrf_token(request, token)


def test_validate_csrf_token_rejects_invalid_token():
    request = create_request()
    auth.create_csrf_token(request)

    with pytest.raises(HTTPException) as exc_info:
        auth.validate_csrf_token(request, "incorrect-token")

    assert exc_info.value.status_code == 403


def test_validate_csrf_token_rejects_missing_token():
    request = create_request()
    auth.create_csrf_token(request)

    with pytest.raises(HTTPException) as exc_info:
        auth.validate_csrf_token(request, None)

    assert exc_info.value.status_code == 403


def test_establish_analyst_session_creates_fresh_session(monkeypatch):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "analyst",
    )

    request = create_request()
    request.session["old_value"] = "old-session-data"

    csrf_token = auth.establish_analyst_session(request)

    assert request.session["analyst_username"] == "analyst"
    assert request.session["csrf_token"] == csrf_token
    assert "old_value" not in request.session


def test_establish_analyst_session_requires_configuration(monkeypatch):
    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "",
    )

    request = create_request()

    with pytest.raises(RuntimeError):
        auth.establish_analyst_session(request)


def test_clear_analyst_session():
    request = create_request()
    request.session["analyst_username"] = "analyst"
    request.session["csrf_token"] = "sample-token"

    auth.clear_analyst_session(request)

    assert request.session == {}

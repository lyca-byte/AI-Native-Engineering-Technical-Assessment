
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings


# Use a name that pytest will not interpret as a test object.
session_test_app = FastAPI()

session_test_app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    session_cookie=settings.SESSION_COOKIE_NAME,
    max_age=settings.SESSION_MAX_AGE_SECONDS,
    same_site="lax",
    https_only=settings.SESSION_COOKIE_SECURE,
)


@session_test_app.post("/test-session/write")
def write_session(request: Request):
    request.session["analyst_username"] = "test-analyst"

    return {"status": "session_created"}


@session_test_app.get("/test-session/read")
def read_session(request: Request):
    return {
        "analyst_username": request.session.get("analyst_username")
    }


def test_session_can_be_created_and_read():
    with TestClient(session_test_app) as client:
        write_response = client.post("/test-session/write")

        assert write_response.status_code == 200
        assert write_response.json()["status"] == "session_created"

        read_response = client.get("/test-session/read")

        assert read_response.status_code == 200
        assert read_response.json()["analyst_username"] == "test-analyst"


def test_session_cookie_has_expected_security_attributes():
    with TestClient(session_test_app) as client:
        response = client.post("/test-session/write")

        cookie = response.headers.get("set-cookie", "").lower()

        assert settings.SESSION_COOKIE_NAME.lower() in cookie
        assert "httponly" in cookie
        assert "samesite=lax" in cookie
        assert "secure" not in cookie


def test_tampered_session_cookie_is_rejected():
    with TestClient(session_test_app) as client:
        response = client.post("/test-session/write")

        cookie_value = response.cookies.get(
            settings.SESSION_COOKIE_NAME
        )

        assert cookie_value is not None

    # Modify the signature portion of the signed cookie.
    signed_value, signature = cookie_value.rsplit(".", 1)

    replacement = "A" if signature[0] != "A" else "B"
    tampered_signature = replacement + signature[1:]
    tampered_cookie = f"{signed_value}.{tampered_signature}"

    # Use a separate client so the original cookie cannot be reused.
    with TestClient(
        session_test_app,
        cookies={
            settings.SESSION_COOKIE_NAME: tampered_cookie
        },
    ) as tampered_client:
        read_response = tampered_client.get("/test-session/read")

        assert read_response.status_code == 200
        assert read_response.json()["analyst_username"] is None

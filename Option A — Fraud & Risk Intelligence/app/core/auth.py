
import hmac
import secrets

from fastapi import Header, HTTPException, Request, status

from app.core.config import settings


def is_analyst_authenticated(request: Request) -> bool:
    """
    Check whether the current session belongs to the configured analyst.

    The session stores the analyst username, not the password.
    """

    session_username = request.session.get("analyst_username")
    configured_username = settings.ANALYST_USERNAME

    if not isinstance(session_username, str):
        return False

    if not configured_username:
        return False

    return hmac.compare_digest(
        session_username,
        configured_username,
    )


def require_analyst(request: Request) -> str:
    """
    FastAPI dependency that protects endpoints requiring authentication.

    Returns the authenticated analyst username.
    Raises HTTP 401 when the session is missing or invalid.
    """

    if not is_analyst_authenticated(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    return request.session["analyst_username"]


def create_csrf_token(request: Request) -> str:
    """
    Create a CSRF token for the current session if one does not exist.

    The token is stored in the signed session cookie.
    """

    token = request.session.get("csrf_token")

    if not isinstance(token, str) or not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token

    return token


def validate_csrf_token(
    request: Request,
    submitted_token: str | None,
) -> None:
    """
    Compare the submitted CSRF token with the token stored in the session.

    Raises HTTP 403 if the token is missing or invalid.
    """

    expected_token = request.session.get("csrf_token")

    if not isinstance(expected_token, str) or not expected_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )

    if not isinstance(submitted_token, str):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )

    if not hmac.compare_digest(expected_token, submitted_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )


def require_csrf_token(
    request: Request,
    x_csrf_token: str | None = Header(
        default=None,
        alias="X-CSRF-Token",
    ),
) -> None:
    """
    FastAPI dependency for validating CSRF tokens from request headers.

    Intended for state-changing API requests.
    """

    validate_csrf_token(request, x_csrf_token)


def establish_analyst_session(request: Request) -> str:
    """
    Establish a fresh authenticated session after successful login.

    Clearing the previous session and generating a new token helps
    prevent session fixation.
    """

    if not settings.ANALYST_USERNAME:
        raise RuntimeError("Analyst authentication is not configured.")

    request.session.clear()

    request.session["analyst_username"] = settings.ANALYST_USERNAME

    csrf_token = secrets.token_urlsafe(32)
    request.session["csrf_token"] = csrf_token

    return csrf_token


def clear_analyst_session(request: Request) -> None:
    """
    Clear the current session during logout.
    """

    request.session.clear()

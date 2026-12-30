
from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.auth import (
    clear_analyst_session,
    create_csrf_token,
    establish_analyst_session,
    is_analyst_authenticated,
    validate_csrf_token,
)
from app.core.config import settings
from app.core.security import verify_password


# Initialize the Jinja2 template renderer.
templates = Jinja2Templates(
    directory=str(settings.TEMPLATE_DIR)
)


# HTML page routes.
router = APIRouter(
    tags=["Web Pages"],
)


def render_login_page(
    request: Request,
    csrf_token: str,
    error_message: str | None = None,
):
    """Render the login page with its CSRF token and optional error."""

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "request": request,
            "app_name": settings.APP_NAME,
            "csrf_token": csrf_token,
            "error_message": error_message,
        },
        headers={
            "Cache-Control": "no-store",
        },
    )


def redirect_if_unauthenticated(request: Request):
    """
    Redirect unauthenticated browser requests to the login page.

    Return None when the analyst is authenticated.
    """

    if not is_analyst_authenticated(request):
        return RedirectResponse(
            url="/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    return None


@router.get("/login", name="login")
def login_page(request: Request):
    """Display the analyst login page."""

    if is_analyst_authenticated(request):
        return RedirectResponse(
            url="/dashboard",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    csrf_token = create_csrf_token(request)

    return render_login_page(
        request=request,
        csrf_token=csrf_token,
    )


@router.post("/login", name="login_submit")
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...),
):
    """Validate credentials and establish an analyst session."""

    validate_csrf_token(request, csrf_token)

    configured_username = settings.ANALYST_USERNAME
    configured_password_hash = settings.ANALYST_PASSWORD_HASH

    username_valid = (
        bool(configured_username)
        and username == configured_username
    )

    password_valid = (
        bool(configured_password_hash)
        and verify_password(password, configured_password_hash)
    )

    if not (username_valid and password_valid):
        return render_login_page(
            request=request,
            csrf_token=create_csrf_token(request),
            error_message="Invalid username or password.",
        )

    establish_analyst_session(request)

    return RedirectResponse(
        url="/dashboard",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/logout", name="logout")
def logout_submit(
    request: Request,
    csrf_token: str = Form(...),
):
    """Validate the session and CSRF token before logging out."""

    if not is_analyst_authenticated(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    validate_csrf_token(request, csrf_token)

    clear_analyst_session(request)

    return RedirectResponse(
        url="/login",
        status_code=status.HTTP_303_SEE_OTHER,
    )



@router.get("/dashboard", name="dashboard")
def dashboard_page(request: Request):
    """Render the dashboard only for authenticated analysts."""

    if not is_analyst_authenticated(request):
        return RedirectResponse(
            url="/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    analyst_username = settings.ANALYST_USERNAME

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "request": request,
            "app_name": settings.APP_NAME,
            "csrf_token": create_csrf_token(request),
            "analyst_username": analyst_username,
        },
        headers={
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/customers/{customer_id}",
    name="customer_detail_page",
)
def customer_detail_page(
    request: Request,
    customer_id: str,
):
    """Render customer details only for authenticated analysts."""

    if not is_analyst_authenticated(request):
        return RedirectResponse(
            url="/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    analyst_username = settings.ANALYST_USERNAME

    return templates.TemplateResponse(
        request=request,
        name="customer_detail.html",
        context={
            "request": request,
            "app_name": settings.APP_NAME,
            "customer_id": customer_id,
            "csrf_token": create_csrf_token(request),
            "analyst_username": analyst_username,
        },
        headers={
            "Cache-Control": "no-store",
        },
    )
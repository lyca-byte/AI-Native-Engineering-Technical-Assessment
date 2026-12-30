
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app.core.config import settings


# Initialize the Jinja2 template renderer.
templates = Jinja2Templates(
    directory=str(settings.TEMPLATE_DIR)
)


# HTML page routes.
router = APIRouter(
    tags=["Web Pages"],
)


@router.get("/dashboard", name="dashboard")
def dashboard_page(request: Request):
    """Render the main investigation dashboard page."""

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "request": request,
            "app_name": settings.APP_NAME,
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
    """Render the investigation detail page for one customer."""

    return templates.TemplateResponse(
        request=request,
        name="customer_detail.html",
        context={
            "request": request,
            "app_name": settings.APP_NAME,
            "customer_id": customer_id,
        },
    )

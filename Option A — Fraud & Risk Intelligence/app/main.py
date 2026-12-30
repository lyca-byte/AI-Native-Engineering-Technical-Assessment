
from fastapi import FastAPI

from app.core.config import settings

from app.api.routes.health import router as health_router
from app.api.routes.customers import router as customers_router
from app.api.routes.risk import router as risk_router
from app.api.routes.reviews import router as reviews_router
from app.api.routes.method_comparison import (
    router as method_comparison_router,
)
from app.api.routes.data_quality import router as data_quality_router


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_DESCRIPTION,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
)


# Register API routers.
app.include_router(health_router)
app.include_router(customers_router)
app.include_router(risk_router)
app.include_router(reviews_router)
app.include_router(method_comparison_router)
app.include_router(data_quality_router)


@app.get("/", tags=["General"])
def root():
    """Return basic application information."""

    return {
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": settings.APP_DESCRIPTION,
        "environment": settings.ENVIRONMENT,
        "status": "running",
    }


@app.get("/health", tags=["General"])
def health_check():
    """Check application health."""

    return {
        "status": "healthy",
        "application": settings.APP_NAME,
    }

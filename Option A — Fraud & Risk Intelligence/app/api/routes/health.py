
from fastapi import APIRouter

from app.core.config import settings


router = APIRouter(
    prefix="/api",
    tags=["API Health"],
)


@router.get("/health")
def health_check():
    """Return API health status and application information."""

    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }

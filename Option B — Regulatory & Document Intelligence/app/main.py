
from fastapi import FastAPI

from app.core.config import settings
from app.api.health import router as health_router
from app.api.qa import router as qa_router


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug
)


app.include_router(health_router)
app.include_router(qa_router)


@app.get("/")
def root():
    """
    Return basic application information.
    """

    return {
        "application": settings.app_name,
        "environment": settings.app_env,
        "status": "running"
    }

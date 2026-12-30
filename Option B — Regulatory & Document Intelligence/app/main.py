
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.health import router as health_router
from app.api.qa import router as qa_router
from app.api.registry import router as registry_router


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
)


# Allow the local frontend development server to access this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


# Register API routers.
app.include_router(health_router)
app.include_router(qa_router)
app.include_router(registry_router)


@app.get("/")
def root():
    """
    Return basic application information.
    """
    return {
        "application": settings.app_name,
        "environment": settings.app_env,
        "status": "running",
    }

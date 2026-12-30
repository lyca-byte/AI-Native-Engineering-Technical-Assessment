
from fastapi import FastAPI

from app.api.routes.requests import router as requests_router


app = FastAPI(
    title="OpsFlow AI",
    description=(
        "AI-assisted operational workflow automation system "
        "with deterministic validation, approval, and execution."
    ),
    version="1.0.0",
)


@app.get(
    "/health",
    tags=["Health"],
)
def health_check() -> dict:
    """
    Check whether the API is running.
    """
    return {
        "status": "healthy",
        "application": "OpsFlow AI",
        "version": "1.0.0",
    }


app.include_router(requests_router)

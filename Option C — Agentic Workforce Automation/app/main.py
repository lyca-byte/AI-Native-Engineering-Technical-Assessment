
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.employees import router as employees_router
from app.api.routes.requests import router as requests_router


load_dotenv()


frontend_url = os.getenv(
    "FRONTEND_URL",
    "http://127.0.0.1:5500",
)

allowed_origins = [
    origin.strip()
    for origin in frontend_url.split(",")
    if origin.strip()
]


app = FastAPI(
    title="OpsFlow AI",
    description=(
        "AI-assisted operational workflow automation system "
        "with deterministic validation, approval, and execution."
    ),
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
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
app.include_router(employees_router)

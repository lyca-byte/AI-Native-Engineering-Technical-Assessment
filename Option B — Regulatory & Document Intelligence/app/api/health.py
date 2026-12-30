
from fastapi import APIRouter


router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    """
    Check whether the application backend is running.
    """

    return {
        "status": "ok",
        "message": "Compliance Obligation Intelligence API is running."
    }

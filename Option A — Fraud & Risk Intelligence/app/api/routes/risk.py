
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.risk_api_service import RiskAPIService
from app.api.review_queue_api_service import ReviewQueueAPIService
from app.core.auth import require_analyst
from app.database.connection import get_db
from app.schemas.risk import ReviewQueueResponse


router = APIRouter(
    prefix="/api",
    tags=["Risk Assessment"],
)


@router.get("/customers/{customer_id}/risk")
def get_customer_risk(
    customer_id: str,
    db: Session = Depends(get_db),
    _: str = Depends(require_analyst),
):
    """Retrieve both risk assessment results for an authenticated analyst."""

    result = RiskAPIService.get_customer_risk(
        db=db,
        customer_id=customer_id,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found.",
        )

    return result


@router.get(
    "/review-queue",
    response_model=ReviewQueueResponse,
)
def get_review_queue(
    selected_method: Literal[
        "rule_based",
        "isolation_forest",
    ] = Query(default="rule_based"),
    db: Session = Depends(get_db),
    _: str = Depends(require_analyst),
):
    """Retrieve the investigation queue for authenticated analysts."""

    try:
        return ReviewQueueAPIService.get_review_queue(
            db=db,
            selected_method=selected_method,
        )

    except ValueError as exc:
        if str(exc) == (
            "No feature snapshots are available for the review queue."
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        raise

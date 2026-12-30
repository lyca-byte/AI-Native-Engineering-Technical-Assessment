
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.review_api_service import ReviewAPIService
from app.core.auth import require_analyst, require_csrf_token
from app.database.connection import get_db
from app.schemas.review import (
    ReviewCreateRequest,
    ReviewResponse,
)


router = APIRouter(
    prefix="/api",
    tags=["Investigation Reviews"],
)


@router.post(
    "/customers/{customer_id}/reviews",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_customer_review(
    customer_id: str,
    request: ReviewCreateRequest,
    db: Session = Depends(get_db),
    _: str = Depends(require_analyst),
    __: None = Depends(require_csrf_token),
):
    """Create an investigation review for an authenticated analyst."""

    result = ReviewAPIService.create_review(
        db=db,
        customer_id=customer_id,
        request=request,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found.",
        )

    return result

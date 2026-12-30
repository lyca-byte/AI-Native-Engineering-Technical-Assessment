
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.method_comparison_api_service import (
    MethodComparisonAPIService,
)
from app.core.auth import require_analyst
from app.database.connection import get_db
from app.schemas.risk import MethodComparisonResponse


router = APIRouter(
    prefix="/api",
    tags=["Method Comparison"],
)


@router.get(
    "/method-comparison",
    response_model=MethodComparisonResponse,
)
def get_method_comparison(
    top_n: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
    _: str = Depends(require_analyst),
):
    """Compare Rule-Based and Isolation Forest results for authenticated analysts."""

    return MethodComparisonAPIService.compare_methods(
        db=db,
        top_n=top_n,
    )

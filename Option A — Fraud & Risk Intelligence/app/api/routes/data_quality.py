
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.data_quality_api_service import DataQualityAPIService
from app.core.auth import require_analyst
from app.database.connection import get_db
from app.schemas.data_quality import DataQualityResponse


router = APIRouter(
    prefix="/api",
    tags=["Data Quality"],
)


@router.get(
    "/data-quality",
    response_model=DataQualityResponse,
)
def get_data_quality(
    db: Session = Depends(get_db),
    _: str = Depends(require_analyst),
):
    """Retrieve a read-only data quality report for authenticated analysts."""

    try:
        return DataQualityAPIService.generate_report(
            db=db,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Required dataset files are not available.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Data quality report could not be generated due to inconsistent data.",
        ) from exc

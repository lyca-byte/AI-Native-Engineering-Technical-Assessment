
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.customer_api_service import CustomerAPIService
from app.database.connection import get_db
from app.schemas.customer import (
    CustomerDetailResponse,
    CustomerListResponse,
)


router = APIRouter(
    prefix="/api/customers",
    tags=["Customers"],
)


@router.get(
    "",
    response_model=CustomerListResponse,
)
def list_customers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1),
    db: Session = Depends(get_db),
):
    """Retrieve customers with pagination."""

    return CustomerAPIService.list_customers(
        db=db,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{customer_id}",
    response_model=CustomerDetailResponse,
)
def get_customer_detail(
    customer_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve complete investigation details for one customer."""

    result = CustomerAPIService.get_customer_detail(
        db=db,
        customer_id=customer_id,
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Customer '{customer_id}' not found.",
        )

    return result


from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.registry import RegistryResponse
from app.services.registry_service import get_registry


router = APIRouter(
    prefix="/api/v1",
    tags=["Obligation Registry"],
)


@router.get(
    "/registry",
    response_model=RegistryResponse,
)
def read_registry(
    role: Literal[
        "viewer",
        "analyst",
        "compliance_officer",
    ] = Query(default="viewer"),
    document_id: str | None = Query(default=None),
    obligation_type: Literal[
        "requirement",
        "prohibition",
    ] | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """
    Retrieve documents and obligations accessible to a role.

    Optional filters:
    - document_id
    - obligation_type
    """

    return get_registry(
        db=db,
        role=role,
        document_id=document_id,
        obligation_type=obligation_type,
    )


from fastapi import APIRouter

from app.services.employee_directory_service import (
    list_active_employees,
)


router = APIRouter(
    prefix="/api/v1/employees",
    tags=["Employees"],
)


@router.get("")
def get_active_employees():
    """
    Retrieve the active employee directory.
    """
    employees = list_active_employees()

    return {
        "items": employees,
        "total": len(employees),
    }

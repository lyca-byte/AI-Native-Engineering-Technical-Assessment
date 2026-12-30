
from app.db.database import get_connection


class EmployeeNotFoundError(Exception):
    """Raised when an employee does not exist in the directory."""


class InactiveEmployeeError(Exception):
    """Raised when an employee account is inactive."""


def get_employee(employee_id: str) -> dict:
    """
    Retrieve an employee by employee ID.

    Raises:
        ValueError: If employee_id is empty.
        EmployeeNotFoundError: If the employee does not exist.
    """
    if not employee_id or not employee_id.strip():
        raise ValueError("Employee ID cannot be empty.")

    normalized_id = employee_id.strip().upper()

    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                employee_id,
                full_name,
                role,
                is_active,
                created_at,
                updated_at
            FROM employees
            WHERE employee_id = ?
            """,
            (normalized_id,),
        ).fetchone()

    if row is None:
        raise EmployeeNotFoundError(
            f"Employee '{normalized_id}' was not found."
        )

    return dict(row)


def get_active_employee(employee_id: str) -> dict:
    """
    Retrieve an employee and ensure the account is active.

    Raises:
        ValueError: If employee_id is empty.
        EmployeeNotFoundError: If the employee does not exist.
        InactiveEmployeeError: If the employee account is inactive.
    """
    employee = get_employee(employee_id)

    if not employee["is_active"]:
        raise InactiveEmployeeError(
            f"Employee '{employee['employee_id']}' is inactive."
        )

    return employee


def get_employee_role(employee_id: str) -> str:
    """
    Retrieve the role of an active employee.
    """
    employee = get_active_employee(employee_id)

    return employee["role"]

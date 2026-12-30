
from app.db.database import get_connection


REQUEST_STATUSES = {
    "Submitted",
    "Processing",
    "Needs Clarification",
    "Pending Approval",
    "Rejected",
    "Approved",
    "Executing",
    "Completed",
    "Failed",
    "Cancelled",
    "Reconciliation Required",
}


class RequestListError(Exception):
    """Base exception for request list errors."""


class InvalidRequestListParametersError(RequestListError):
    """Raised when request list filters or pagination are invalid."""


def list_requests(
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    employee_id: str | None = None,
) -> dict:
    """
    Retrieve a paginated list of operational requests.

    Results are ordered by newest creation timestamp first.

    Args:
        limit: Maximum number of records to return (1-100).
        offset: Number of records to skip.
        status: Optional request status filter.
        employee_id: Optional employee ID filter.

    Returns:
        A dictionary containing:
        - items: List of request summaries.
        - total: Total records matching the filters.
        - limit: Applied page size.
        - offset: Applied pagination offset.

    Raises:
        InvalidRequestListParametersError:
            If pagination or filter parameters are invalid.
    """
    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= 100
    ):
        raise InvalidRequestListParametersError(
            "Limit must be an integer between 1 and 100."
        )

    if (
        isinstance(offset, bool)
        or not isinstance(offset, int)
        or offset < 0
    ):
        raise InvalidRequestListParametersError(
            "Offset must be a non-negative integer."
        )

    normalized_status = None

    if status is not None:
        if not isinstance(status, str) or not status.strip():
            raise InvalidRequestListParametersError(
                "Status must be a non-empty string."
            )

        normalized_status = status.strip()

        if normalized_status not in REQUEST_STATUSES:
            raise InvalidRequestListParametersError(
                f"Unsupported request status: '{normalized_status}'."
            )

    normalized_employee_id = None

    if employee_id is not None:
        if not isinstance(employee_id, str) or not employee_id.strip():
            raise InvalidRequestListParametersError(
                "Employee ID must be a non-empty string."
            )

        normalized_employee_id = employee_id.strip().upper()

    conditions = []
    parameters = []

    if normalized_status is not None:
        conditions.append("requests.status = ?")
        parameters.append(normalized_status)

    if normalized_employee_id is not None:
        conditions.append("requests.employee_id = ?")
        parameters.append(normalized_employee_id)

    where_clause = ""

    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    with get_connection() as connection:
        total_row = connection.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM requests
            {where_clause}
            """,
            parameters,
        ).fetchone()

        rows = connection.execute(
            f"""
            SELECT
                requests.request_id,
                requests.employee_id,
                employees.full_name AS employee_name,
                requests.description,
                requests.category,
                requests.status,
                requests.created_at,
                requests.updated_at
            FROM requests
            JOIN employees
                ON employees.employee_id = requests.employee_id
            {where_clause}
            ORDER BY
                requests.created_at DESC,
                requests.request_id DESC
            LIMIT ? OFFSET ?
            """,
            [*parameters, limit, offset],
        ).fetchall()

    return {
        "items": [dict(row) for row in rows],
        "total": total_row["total"],
        "limit": limit,
        "offset": offset,
    }

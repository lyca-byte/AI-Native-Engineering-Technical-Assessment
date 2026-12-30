
from app.db.database import get_connection


class ApprovalHistoryError(Exception):
    """Base exception for approval history errors."""


class ApprovalHistoryRequestNotFoundError(ApprovalHistoryError):
    """Raised when the requested record does not exist."""


def get_approval_history(request_id: str) -> list[dict]:
    """
    Retrieve approval decisions recorded for a request.

    Results are ordered chronologically and include the approver's
    current employee name and role.

    Raises:
        ApprovalHistoryRequestNotFoundError:
            If the request does not exist.
    """
    if not request_id or not request_id.strip():
        raise ValueError("Request ID cannot be empty.")

    normalized_request_id = request_id.strip()

    with get_connection() as connection:
        request = connection.execute(
            """
            SELECT request_id
            FROM requests
            WHERE request_id = ?
            """,
            (normalized_request_id,),
        ).fetchone()

        if request is None:
            raise ApprovalHistoryRequestNotFoundError(
                f"Request '{normalized_request_id}' was not found."
            )

        rows = connection.execute(
            """
            SELECT
                approvals.approval_id,
                approvals.request_id,
                approvals.approver_employee_id,
                employees.full_name AS approver_name,
                employees.role AS approver_role,
                approvals.decision,
                approvals.comments,
                approvals.created_at
            FROM approvals
            LEFT JOIN employees
                ON employees.employee_id =
                   approvals.approver_employee_id
            WHERE approvals.request_id = ?
            ORDER BY
                approvals.created_at ASC,
                approvals.approval_id ASC
            """,
            (normalized_request_id,),
        ).fetchall()

    return [dict(row) for row in rows]

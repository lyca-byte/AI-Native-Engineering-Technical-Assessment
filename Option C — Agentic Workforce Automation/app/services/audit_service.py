
import json

from app.db.database import get_connection


class AuditServiceError(Exception):
    """Base exception for audit service errors."""


class AuditRequestNotFoundError(AuditServiceError):
    """Raised when the requested record does not exist."""


class InvalidAuditDataError(AuditServiceError):
    """Raised when stored audit data cannot be processed."""


def get_request_audit_history(
    request_id: str,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """
    Retrieve audit history for one operational request.

    Events are returned in chronological order, from oldest
    to newest. Pagination is supported through limit and offset.

    Args:
        request_id: Identifier of the operational request.
        limit: Maximum number of audit records to retrieve.
        offset: Number of audit records to skip.

    Returns:
        A list of audit records containing:
        - audit_id
        - event_id
        - request_id
        - actor_employee_id
        - action
        - details
        - created_at

    Raises:
        AuditRequestNotFoundError:
            If the requested operational request does not exist.

        ValueError:
            If limit or offset has an invalid value.

        InvalidAuditDataError:
            If an audit record contains invalid JSON data.
    """
    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("Limit must be an integer.")

    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100.")

    if not isinstance(offset, int) or isinstance(offset, bool):
        raise ValueError("Offset must be an integer.")

    if offset < 0:
        raise ValueError("Offset cannot be negative.")

    with get_connection() as connection:
        request = connection.execute(
            """
            SELECT request_id
            FROM requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if request is None:
            raise AuditRequestNotFoundError(
                f"Request '{request_id}' was not found."
            )

        rows = connection.execute(
            """
            SELECT
                audit_id,
                event_id,
                request_id,
                actor_employee_id,
                action,
                details_json,
                created_at
            FROM audit_logs
            WHERE request_id = ?
            ORDER BY created_at ASC, audit_id ASC
            LIMIT ?
            OFFSET ?
            """,
            (request_id, limit, offset),
        ).fetchall()

    audit_history = []

    for row in rows:
        try:
            details = (
                json.loads(row["details_json"])
                if row["details_json"] is not None
                else None
            )
        except (json.JSONDecodeError, TypeError) as error:
            raise InvalidAuditDataError(
                f"Audit record {row['audit_id']} contains invalid JSON."
            ) from error

        audit_history.append({
            "audit_id": row["audit_id"],
            "event_id": row["event_id"],
            "request_id": row["request_id"],
            "actor_employee_id": row["actor_employee_id"],
            "action": row["action"],
            "details": details,
            "created_at": row["created_at"],
        })

    return audit_history


import json
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from app.db.database import get_connection, serialize_json
from app.schemas.approval import (
    ApprovalResponse,
    ApprovalSubmission,
)
from app.services.employee_service import get_active_employee


class RequestNotFoundError(Exception):
    """Raised when the requested record does not exist."""


class ApprovalNotAllowedError(Exception):
    """Raised when an employee is not authorized to approve a request."""


class DuplicateApprovalError(Exception):
    """Raised when an approval decision has already been submitted."""


class ApprovalWorkflowError(Exception):
    """Raised when an approval workflow cannot be processed."""


def get_current_timestamp() -> str:
    """Return the current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def submit_approval(
    request_id: str,
    submission: ApprovalSubmission,
) -> ApprovalResponse:
    """
    Process an employee approval decision.

    Processing sequence:
    1. Verify that the approver is an active employee.
    2. Start an immediate SQLite transaction.
    3. Retrieve the request and its required approver roles.
    4. Verify that the request is waiting for approval.
    5. Prevent self-approval.
    6. Verify that the employee has a required approver role.
    7. Prevent duplicate decisions by employee or role.
    8. Save the approval decision and audit event.
    9. Update the request status based on all decisions.
    """

    approver = get_active_employee(
        submission.approver_employee_id
    )

    approver_id = approver["employee_id"]
    approver_role = approver["role"]

    timestamp = get_current_timestamp()

    with get_connection() as connection:
        # Acquire the write lock before checking existing approvals.
        # This prevents concurrent approval submissions from passing
        # the same duplicate checks simultaneously.
        connection.execute("BEGIN IMMEDIATE")

        request = connection.execute(
            """
            SELECT
                request_id,
                employee_id,
                status,
                required_approvers_json
            FROM requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if request is None:
            raise RequestNotFoundError(
                f"Request '{request_id}' was not found."
            )

        if request["status"] != "Pending Approval":
            raise ApprovalWorkflowError(
                "This request is not waiting for approval."
            )

        if request["employee_id"] == approver_id:
            raise ApprovalNotAllowedError(
                "Employees cannot approve their own requests."
            )

        try:
            required_approvers = json.loads(
                request["required_approvers_json"] or "[]"
            )
        except json.JSONDecodeError as error:
            raise ApprovalWorkflowError(
                "The request contains invalid approval policy data."
            ) from error

        if (
            not isinstance(required_approvers, list)
            or not required_approvers
            or not all(
                isinstance(role, str)
                for role in required_approvers
            )
        ):
            raise ApprovalWorkflowError(
                "The request has no valid required approver roles."
            )

        if approver_role not in required_approvers:
            raise ApprovalNotAllowedError(
                f"Role '{approver_role}' is not authorized "
                "to approve this request."
            )

        existing_employee_approval = connection.execute(
            """
            SELECT approval_id
            FROM approvals
            WHERE request_id = ?
              AND approver_employee_id = ?
            """,
            (request_id, approver_id),
        ).fetchone()

        if existing_employee_approval is not None:
            raise DuplicateApprovalError(
                "This employee has already submitted a decision."
            )

        # Only one employee per required role may submit a decision.
        existing_role_approval = connection.execute(
            """
            SELECT approvals.approval_id
            FROM approvals
            JOIN employees
                ON employees.employee_id =
                   approvals.approver_employee_id
            WHERE approvals.request_id = ?
              AND employees.role = ?
            """,
            (request_id, approver_role),
        ).fetchone()

        if existing_role_approval is not None:
            raise DuplicateApprovalError(
                f"Role '{approver_role}' has already submitted "
                "a decision for this request."
            )

        try:
            connection.execute(
                """
                INSERT INTO approvals (
                    request_id,
                    approver_employee_id,
                    decision,
                    comments,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    request_id,
                    approver_id,
                    submission.decision,
                    submission.comments,
                    timestamp,
                ),
            )
        except sqlite3.IntegrityError as error:
            raise DuplicateApprovalError(
                "An approval decision already exists for this employee."
            ) from error

        if submission.decision == "rejected":
            new_status = "Rejected"
            pending_approvers = []

        else:
            approved_roles = {
                row["role"]
                for row in connection.execute(
                    """
                    SELECT DISTINCT employees.role
                    FROM approvals
                    JOIN employees
                        ON employees.employee_id =
                           approvals.approver_employee_id
                    WHERE approvals.request_id = ?
                      AND approvals.decision = 'approved'
                    """,
                    (request_id,),
                ).fetchall()
            }

            pending_approvers = [
                role
                for role in required_approvers
                if role not in approved_roles
            ]

            if pending_approvers:
                new_status = "Pending Approval"
            else:
                new_status = "Approved"

        connection.execute(
            """
            UPDATE requests
            SET status = ?,
                updated_at = ?
            WHERE request_id = ?
            """,
            (new_status, timestamp, request_id),
        )

        connection.execute(
            """
            INSERT INTO audit_logs (
                event_id,
                request_id,
                actor_employee_id,
                action,
                details_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid4()),
                request_id,
                approver_id,
                "approval_submitted",
                serialize_json({
                    "approver_role": approver_role,
                    "decision": submission.decision,
                    "comments": submission.comments,
                    "request_status": new_status,
                    "pending_approvers": pending_approvers,
                }),
                timestamp,
            ),
        )

    if new_status == "Rejected":
        message = "Request rejected by an authorized approver."

    elif new_status == "Approved":
        message = "All required approvals have been completed."

    else:
        message = "Approval recorded. Waiting for the remaining approvers."

    return ApprovalResponse(
        request_id=request_id,
        approver_employee_id=approver_id,
        decision=submission.decision,
        status=new_status,
        message=message,
        pending_approvers=pending_approvers,
    )

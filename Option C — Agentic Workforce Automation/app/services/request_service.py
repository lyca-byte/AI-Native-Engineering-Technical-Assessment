
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from app.db.database import get_connection, serialize_json
from app.schemas.request import (
    RequestSubmission,
    RequestSubmissionResponse,
)
from app.services.classification_service import (
    classify_request,
    ClassificationServiceError,
)
from app.services.employee_service import get_active_employee
from app.services.policy_service import (
    determine_required_approvers,
    PolicyEvaluationError,
)
from app.services.validation_service import validate_request


class SubmissionConflictError(Exception):
    """Raised when a submission key is reused for different request data."""


def get_current_timestamp() -> str:
    """Return the current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def record_audit_log(
    request_id: str | None,
    actor_employee_id: str | None,
    action: str,
    details: dict | None = None,
) -> None:
    """Record an event in the audit_logs table."""
    with get_connection() as connection:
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
                actor_employee_id,
                action,
                serialize_json(details) if details is not None else None,
                get_current_timestamp(),
            ),
        )


def create_request_record(
    request_id: str,
    employee_id: str,
    description: str,
    submission_key: str,
) -> None:
    """Save a new request before starting AI classification."""
    timestamp = get_current_timestamp()

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO requests (
                request_id,
                submission_key,
                employee_id,
                description,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request_id,
                submission_key,
                employee_id,
                description,
                "Submitted",
                timestamp,
                timestamp,
            ),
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
                employee_id,
                "request_submitted",
                serialize_json({
                    "status": "Submitted",
                    "submission_key": submission_key,
                }),
                timestamp,
            ),
        )


def find_existing_submission(
    submission_key: str,
    employee_id: str,
    description: str,
) -> RequestSubmissionResponse | None:
    """Find an existing request using its submission key."""
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT request_id, employee_id, description, status
            FROM requests
            WHERE submission_key = ?
            """,
            (submission_key,),
        ).fetchone()

    if row is None:
        return None

    if (
        row["employee_id"] != employee_id
        or row["description"] != description
    ):
        raise SubmissionConflictError(
            "Submission key has already been used for different request data."
        )

    return RequestSubmissionResponse(
        request_id=row["request_id"],
        employee_id=row["employee_id"],
        status=row["status"],
        message="This request was already submitted.",
    )


def update_request_status(
    request_id: str,
    status: str,
    actor_employee_id: str | None,
    action: str,
    details: dict | None = None,
) -> None:
    """Update request status and record the corresponding audit event."""
    timestamp = get_current_timestamp()

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE requests
            SET status = ?,
                updated_at = ?
            WHERE request_id = ?
            """,
            (status, timestamp, request_id),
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
                actor_employee_id,
                action,
                serialize_json(details) if details is not None else None,
                timestamp,
            ),
        )


def save_classification_result(
    request_id: str,
    category: str,
    extracted_data: dict,
    validation_errors: dict,
    required_approvers: list[str],
    status: str,
    actor_employee_id: str,
) -> None:
    """Persist classification, validation, and policy results."""
    timestamp = get_current_timestamp()

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE requests
            SET category = ?,
                extracted_data_json = ?,
                validation_errors_json = ?,
                required_approvers_json = ?,
                status = ?,
                updated_at = ?
            WHERE request_id = ?
            """,
            (
                category,
                serialize_json(extracted_data),
                serialize_json(validation_errors),
                serialize_json(required_approvers),
                status,
                timestamp,
                request_id,
            ),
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
                actor_employee_id,
                "request_classified",
                serialize_json({
                    "category": category,
                    "status": status,
                    "validation": validation_errors,
                    "required_approvers": required_approvers,
                }),
                timestamp,
            ),
        )


def submit_request(
    submission: RequestSubmission,
) -> RequestSubmissionResponse:
    """
    Submit and process an employee operational request.

    Processing sequence:
    1. Verify the employee is active.
    2. Check for an existing submission key.
    3. Persist the request and initial audit event.
    4. Update the status to Processing.
    5. Classify the request using Gemini.
    6. Validate extracted data deterministically.
    7. Evaluate the deterministic approval policy.
    8. Persist classification, validation, and approver requirements.
    """
    employee = get_active_employee(submission.employee_id)
    employee_id = employee["employee_id"]

    submission_key = submission.submission_key or str(uuid4())

    existing_request = find_existing_submission(
        submission_key=submission_key,
        employee_id=employee_id,
        description=submission.description,
    )

    if existing_request is not None:
        return existing_request

    request_id = str(uuid4())

    try:
        create_request_record(
            request_id=request_id,
            employee_id=employee_id,
            description=submission.description,
            submission_key=submission_key,
        )

    except sqlite3.IntegrityError:
        existing_request = find_existing_submission(
            submission_key=submission_key,
            employee_id=employee_id,
            description=submission.description,
        )

        if existing_request is not None:
            return existing_request

        raise

    update_request_status(
        request_id=request_id,
        status="Processing",
        actor_employee_id=employee_id,
        action="request_processing_started",
    )

    try:
        classification = classify_request(submission.description)

    except ClassificationServiceError:
        update_request_status(
            request_id=request_id,
            status="Failed",
            actor_employee_id=employee_id,
            action="classification_failed",
            details={
                "reason": "AI classification could not be completed."
            },
        )

        return RequestSubmissionResponse(
            request_id=request_id,
            employee_id=employee_id,
            status="Failed",
            message=(
                "Request was saved, but AI classification failed. "
                "The request requires further processing."
            ),
        )

    validation = validate_request(classification)

    validation_data = {
        "is_valid": validation.is_valid,
        "missing_fields": validation.missing_fields,
        "errors": validation.errors,
        "message": validation.message,
    }

    extracted_data = classification.extracted_data.model_dump()

    if not validation.is_valid:
        final_status = "Needs Clarification"
        required_approvers = []
        response_message = validation.message

    else:
        try:
            required_approvers = determine_required_approvers(
                category=classification.category,
                extracted_data=extracted_data,
            )

            final_status = "Pending Approval"
            response_message = (
                "Request classified, validated, and routed successfully. "
                "It is waiting for the required approvals."
            )

        except PolicyEvaluationError as error:
            final_status = "Failed"
            required_approvers = []
            response_message = (
                "Request could not be evaluated by the approval policy."
            )

            validation_data["errors"].append(str(error))
            validation_data["message"] = response_message

    save_classification_result(
        request_id=request_id,
        category=classification.category,
        extracted_data=extracted_data,
        validation_errors=validation_data,
        required_approvers=required_approvers,
        status=final_status,
        actor_employee_id=employee_id,
    )

    return RequestSubmissionResponse(
        request_id=request_id,
        employee_id=employee_id,
        status=final_status,
        message=response_message,
    )

import json
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid4, uuid5

from app.db.database import get_connection, serialize_json
from app.integrations.mock_erp import (
    process_invoice_payment,
    MockERPError,
    MockERPFailureError,
    MockERPTimeoutError,
    MockERPValidationError,
)
from app.integrations.mock_operations import (
    process_system_access,
    process_leave_request,
    process_equipment_request,
    MockOperationError,
    MockOperationFailureError,
    MockOperationTimeoutError,
    MockOperationValidationError,
)


class ExecutionError(Exception):
    """Base exception for execution workflow errors."""


class ExecutionNotAllowedError(ExecutionError):
    """Raised when a request is not eligible for execution."""


class ExecutionAlreadyInProgressError(ExecutionError):
    """Raised when an execution is already in progress."""


class ExecutionReconciliationRequiredError(ExecutionError):
    """Raised when an execution outcome is unknown."""


class ExecutionConflictError(ExecutionError):
    """Raised when an existing execution conflicts with a new attempt."""


def get_current_timestamp() -> str:
    """Return the current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def generate_idempotency_key(
    request_id: str,
    action_type: str,
) -> str:
    """
    Generate a stable idempotency key for one logical action.

    The same request ID and action type always produce the same key.
    """
    return str(
        uuid5(
            NAMESPACE_URL,
            f"opsflow-ai:{request_id}:{action_type}",
        )
    )


def get_action_type(category: str) -> str:
    """Map a request category to its execution action type."""
    action_types = {
        "invoice_payment": "invoice_payment",
        "system_access": "system_access",
        "leave_request": "leave_request",
        "equipment_request": "equipment_request",
    }

    action_type = action_types.get(category)

    if action_type is None:
        raise ExecutionNotAllowedError(
            f"Unsupported request category: {category}"
        )

    return action_type


def verify_required_approvals(
    connection,
    request_id: str,
    required_approvers: list[str],
) -> None:
    """
    Verify that every required approver role has approved the request.

    Approval roles are resolved using the current employee directory.
    """
    if (
        not required_approvers
        or not all(isinstance(role, str) for role in required_approvers)
    ):
        raise ExecutionNotAllowedError(
            "The request has no valid required approver roles."
        )

    rows = connection.execute(
        """
        SELECT
            employees.role,
            approvals.decision
        FROM approvals
        JOIN employees
            ON employees.employee_id =
               approvals.approver_employee_id
        WHERE approvals.request_id = ?
        """,
        (request_id,),
    ).fetchall()

    approved_roles = {
        row["role"]
        for row in rows
        if row["decision"] == "approved"
    }

    rejected_roles = {
        row["role"]
        for row in rows
        if row["decision"] == "rejected"
    }

    if rejected_roles.intersection(required_approvers):
        raise ExecutionNotAllowedError(
            "At least one required approver rejected this request."
        )

    pending_roles = [
        role
        for role in required_approvers
        if role not in approved_roles
    ]

    if pending_roles:
        raise ExecutionNotAllowedError(
            "The request does not have all required approvals. "
            f"Pending roles: {', '.join(pending_roles)}"
        )


def load_request_for_execution(request_id: str) -> dict:
    """Load the request and its extracted data from SQLite."""
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                requests.request_id,
                requests.employee_id,
                requests.category,
                requests.extracted_data_json,
                requests.required_approvers_json,
                requests.status,
                employees.full_name
            FROM requests
            JOIN employees
                ON employees.employee_id = requests.employee_id
            WHERE requests.request_id = ?
            """,
            (request_id,),
        ).fetchone()

    if row is None:
        raise ExecutionNotAllowedError(
            f"Request '{request_id}' was not found."
        )

    try:
        extracted_data = json.loads(
            row["extracted_data_json"] or "{}"
        )
        required_approvers = json.loads(
            row["required_approvers_json"] or "[]"
        )
    except json.JSONDecodeError as error:
        raise ExecutionError(
            "Request contains invalid JSON data."
        ) from error

    if not isinstance(extracted_data, dict):
        raise ExecutionError(
            "Request extracted data must be a JSON object."
        )

    if (
        not isinstance(required_approvers, list)
        or not all(isinstance(role, str) for role in required_approvers)
    ):
        raise ExecutionError(
            "Request approval policy data is invalid."
        )

    return {
        "request_id": row["request_id"],
        "employee_id": row["employee_id"],
        "employee_name": row["full_name"],
        "category": row["category"],
        "extracted_data": extracted_data,
        "required_approvers": required_approvers,
        "status": row["status"],
    }


def prepare_integration_call(
    request: dict,
    idempotency_key: str,
):
    """
    Prepare the appropriate integration call for the request category.

    Returns a callable so the external operation can be invoked
    after the execution claim has been committed.
    """
    category = request["category"]
    data = request["extracted_data"]
    employee_name = data.get("employee") or request["employee_name"]

    if category == "invoice_payment":
        required_fields = [
            "invoice_number",
            "vendor",
            "amount",
            "currency",
        ]

        for field in required_fields:
            if not data.get(field):
                raise ExecutionNotAllowedError(
                    f"Required invoice field '{field}' is missing."
                )

        return lambda: process_invoice_payment(
            request_id=request["request_id"],
            invoice_number=data["invoice_number"],
            vendor=data["vendor"],
            amount=data["amount"],
            currency=data["currency"],
            idempotency_key=idempotency_key,
        )

    if category == "system_access":
        required_fields = [
            "system",
            "access_level",
            "justification",
        ]

        for field in required_fields:
            if not data.get(field):
                raise ExecutionNotAllowedError(
                    f"Required system access field '{field}' is missing."
                )

        return lambda: process_system_access(
            employee=employee_name,
            system=data["system"],
            access_level=data["access_level"],
            justification=data["justification"],
        )

    if category == "leave_request":
        required_fields = [
            "leave_type",
            "start_date",
            "end_date",
        ]

        for field in required_fields:
            if not data.get(field):
                raise ExecutionNotAllowedError(
                    f"Required leave field '{field}' is missing."
                )

        return lambda: process_leave_request(
            employee=employee_name,
            leave_type=data["leave_type"],
            start_date=data["start_date"],
            end_date=data["end_date"],
        )

    if category == "equipment_request":
        required_fields = [
            "equipment",
            "quantity",
            "estimated_cost",
            "justification",
        ]

        for field in required_fields:
            if data.get(field) is None or data.get(field) == "":
                raise ExecutionNotAllowedError(
                    f"Required equipment field '{field}' is missing."
                )

        return lambda: process_equipment_request(
            employee=employee_name,
            equipment=data["equipment"],
            quantity=data["quantity"],
            estimated_cost=data["estimated_cost"],
            justification=data["justification"],
        )

    raise ExecutionNotAllowedError(
        f"Unsupported request category: {category}"
    )


def claim_execution(
    request: dict,
    action_type: str,
    idempotency_key: str,
) -> dict | None:
    """
    Atomically claim an execution before calling an integration.

    Returns an existing successful result when available.
    Returns None when a new execution attempt has been claimed.

    Existing pending or unknown executions are never retried
    automatically.

    A successful execution replay does not require approval
    verification because it does not initiate a new operation.
    """
    request_id = request["request_id"]
    timestamp = get_current_timestamp()

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        current_request = connection.execute(
            """
            SELECT status
            FROM requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if current_request is None:
            raise ExecutionNotAllowedError(
                f"Request '{request_id}' was not found."
            )

        existing = connection.execute(
            """
            SELECT
                execution_id,
                idempotency_key,
                status,
                attempt_count,
                tool_response_json
            FROM executions
            WHERE request_id = ?
              AND action_type = ?
            """,
            (request_id, action_type),
        ).fetchone()

        if existing is not None:
            if existing["idempotency_key"] != idempotency_key:
                raise ExecutionConflictError(
                    "Existing execution has a different idempotency key."
                )

            if existing["status"] == "succeeded":
                if current_request["status"] != "Completed":
                    raise ExecutionConflictError(
                        "Execution succeeded, but the request status "
                        "is not Completed."
                    )

                try:
                    response = json.loads(
                        existing["tool_response_json"] or "{}"
                    )
                except json.JSONDecodeError:
                    response = {}

                return {
                    "success": True,
                    "already_processed": True,
                    "message": "Execution was already completed.",
                    "execution": response,
                }

        # Approval verification is required for every operation
        # that may initiate a new integration call or retry.
        verify_required_approvals(
            connection,
            request_id,
            request["required_approvers"],
        )

        if existing is not None:
            if existing["status"] == "pending":
                raise ExecutionAlreadyInProgressError(
                    "An execution is already pending. "
                    "Automatic retry is not allowed."
                )

            if existing["status"] == "unknown":
                raise ExecutionReconciliationRequiredError(
                    "The previous execution outcome is unknown. "
                    "Reconciliation is required before another attempt."
                )

            if existing["status"] == "failed":
                if current_request["status"] != "Failed":
                    raise ExecutionConflictError(
                        "Request and execution statuses are inconsistent."
                    )

                connection.execute(
                    """
                    UPDATE executions
                    SET status = 'pending',
                        attempt_count = attempt_count + 1,
                        tool_response_json = NULL,
                        updated_at = ?
                    WHERE execution_id = ?
                    """,
                    (timestamp, existing["execution_id"]),
                )

            else:
                raise ExecutionConflictError(
                    f"Unsupported existing execution status: "
                    f"{existing['status']}"
                )

        else:
            if current_request["status"] != "Approved":
                raise ExecutionNotAllowedError(
                    "Only approved requests can be executed."
                )

            connection.execute(
                """
                INSERT INTO executions (
                    request_id,
                    action_type,
                    idempotency_key,
                    status,
                    attempt_count,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, 'pending', 1, ?, ?)
                """,
                (
                    request_id,
                    action_type,
                    idempotency_key,
                    timestamp,
                    timestamp,
                ),
            )

        connection.execute(
            """
            UPDATE requests
            SET status = 'Executing',
                updated_at = ?
            WHERE request_id = ?
            """,
            (timestamp, request_id),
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
                None,
                "execution_started",
                serialize_json({
                    "action_type": action_type,
                    "idempotency_key": idempotency_key,
                }),
                timestamp,
            ),
        )

    return None


def update_execution_result(
    request_id: str,
    action_type: str,
    execution_status: str,
    request_status: str,
    response: dict,
) -> None:
    """
    Persist the execution result, request status, and audit event
    in one SQLite transaction.
    """
    timestamp = get_current_timestamp()

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        connection.execute(
            """
            UPDATE executions
            SET status = ?,
                tool_response_json = ?,
                updated_at = ?
            WHERE request_id = ?
              AND action_type = ?
            """,
            (
                execution_status,
                serialize_json(response),
                timestamp,
                request_id,
                action_type,
            ),
        )

        connection.execute(
            """
            UPDATE requests
            SET status = ?,
                updated_at = ?
            WHERE request_id = ?
            """,
            (request_status, timestamp, request_id),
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
                None,
                f"execution_{execution_status}",
                serialize_json({
                    "action_type": action_type,
                    "request_status": request_status,
                    "response": response,
                }),
                timestamp,
            ),
        )


def execute_request(request_id: str) -> dict:
    """
    Execute an approved operational request through its mock integration.

    Processing sequence:
    1. Load the request and extracted data.
    2. Determine the action type and stable idempotency key.
    3. Prepare the appropriate integration call.
    4. Atomically claim the execution.
    5. Invoke the mock integration.
    6. Persist success, known failure, or unknown outcome.
    7. Return the execution result.
    """
    request = load_request_for_execution(request_id)

    action_type = get_action_type(request["category"])

    idempotency_key = generate_idempotency_key(
        request_id=request_id,
        action_type=action_type,
    )

    integration_call = prepare_integration_call(
        request=request,
        idempotency_key=idempotency_key,
    )

    existing_result = claim_execution(
        request=request,
        action_type=action_type,
        idempotency_key=idempotency_key,
    )

    if existing_result is not None:
        return existing_result

    try:
        integration_result = integration_call()

    except (MockERPTimeoutError, MockOperationTimeoutError) as error:
        response = {
            "success": False,
            "outcome": "unknown",
            "error": str(error),
            "message": (
                "The integration response timed out. "
                "Manual reconciliation is required."
            ),
        }

        update_execution_result(
            request_id=request_id,
            action_type=action_type,
            execution_status="unknown",
            request_status="Reconciliation Required",
            response=response,
        )

        raise ExecutionReconciliationRequiredError(
            response["message"]
        ) from error

    except (
        MockERPFailureError,
        MockERPValidationError,
        MockOperationFailureError,
        MockOperationValidationError,
    ) as error:
        response = {
            "success": False,
            "outcome": "failed",
            "error": str(error),
        }

        update_execution_result(
            request_id=request_id,
            action_type=action_type,
            execution_status="failed",
            request_status="Failed",
            response=response,
        )

        raise ExecutionError(
            f"Integration execution failed: {error}"
        ) from error

    except (MockERPError, MockOperationError) as error:
        response = {
            "success": False,
            "outcome": "unknown",
            "error": str(error),
            "message": (
                "The integration returned an unexpected error. "
                "The outcome must be reconciled before retrying."
            ),
        }

        update_execution_result(
            request_id=request_id,
            action_type=action_type,
            execution_status="unknown",
            request_status="Reconciliation Required",
            response=response,
        )

        raise ExecutionReconciliationRequiredError(
            response["message"]
        ) from error

    except Exception as error:
        response = {
            "success": False,
            "outcome": "unknown",
            "error": str(error),
            "message": (
                "An unexpected error occurred during integration. "
                "The external outcome cannot be confirmed."
            ),
        }

        update_execution_result(
            request_id=request_id,
            action_type=action_type,
            execution_status="unknown",
            request_status="Reconciliation Required",
            response=response,
        )

        raise ExecutionReconciliationRequiredError(
            response["message"]
        ) from error

    response = {
        "success": True,
        "outcome": "succeeded",
        "integration_result": integration_result,
    }

    update_execution_result(
        request_id=request_id,
        action_type=action_type,
        execution_status="succeeded",
        request_status="Completed",
        response=response,
    )

    return {
        "success": True,
        "already_processed": False,
        "message": "Request execution completed successfully.",
        "execution": response,
    }
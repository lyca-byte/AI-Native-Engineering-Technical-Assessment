
import json

from app.db.database import get_connection


class RequestQueryError(Exception):
    """Base exception for request query errors."""


class RequestQueryNotFoundError(RequestQueryError):
    """Raised when a requested record does not exist."""


class InvalidRequestDataError(RequestQueryError):
    """Raised when stored request or execution data is invalid."""


def parse_json_field(
    value: str | None,
    field_name: str,
    expected_type: type,
    allow_none: bool = False,
):
    """
    Parse a JSON database field and validate its expected Python type.
    """
    if value is None:
        if allow_none:
            return None

        raise InvalidRequestDataError(
            f"Stored field '{field_name}' is empty."
        )

    try:
        parsed_value = json.loads(value)
    except (json.JSONDecodeError, TypeError) as error:
        raise InvalidRequestDataError(
            f"Stored field '{field_name}' contains invalid JSON."
        ) from error

    if not isinstance(parsed_value, expected_type):
        raise InvalidRequestDataError(
            f"Stored field '{field_name}' has an invalid data structure."
        )

    return parsed_value


def get_request_details(request_id: str) -> dict:
    """
    Retrieve an operational request and its related employee information.

    Returns:
        A dictionary containing request details, classification,
        validation results, and required approver roles.

    Raises:
        RequestQueryNotFoundError:
            If the request does not exist.

        InvalidRequestDataError:
            If stored JSON data cannot be processed.
    """
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                requests.request_id,
                requests.submission_key,
                requests.employee_id,
                employees.full_name AS employee_name,
                requests.description,
                requests.document_ref,
                requests.category,
                requests.extracted_data_json,
                requests.validation_errors_json,
                requests.required_approvers_json,
                requests.status,
                requests.created_at,
                requests.updated_at
            FROM requests
            JOIN employees
                ON employees.employee_id = requests.employee_id
            WHERE requests.request_id = ?
            """,
            (request_id,),
        ).fetchone()

    if row is None:
        raise RequestQueryNotFoundError(
            f"Request '{request_id}' was not found."
        )

    extracted_data = (
        parse_json_field(
            row["extracted_data_json"],
            "extracted_data",
            dict,
            allow_none=True,
        )
    )

    validation = (
        parse_json_field(
            row["validation_errors_json"],
            "validation_errors",
            dict,
            allow_none=True,
        )
    )

    required_approvers = (
        parse_json_field(
            row["required_approvers_json"],
            "required_approvers",
            list,
            allow_none=True,
        )
    )

    if required_approvers is not None and not all(
        isinstance(role, str)
        for role in required_approvers
    ):
        raise InvalidRequestDataError(
            "Stored required approver roles contain invalid values."
        )

    return {
        "request_id": row["request_id"],
        "submission_key": row["submission_key"],
        "employee_id": row["employee_id"],
        "employee_name": row["employee_name"],
        "description": row["description"],
        "document_ref": row["document_ref"],
        "category": row["category"],
        "extracted_data": extracted_data,
        "validation": validation,
        "required_approvers": required_approvers,
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_execution_details(request_id: str) -> dict:
    """
    Retrieve the execution record associated with an operational request.

    Raises:
        RequestQueryNotFoundError:
            If the request or its execution record does not exist.

        InvalidRequestDataError:
            If stored execution response JSON is invalid.
    """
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
            raise RequestQueryNotFoundError(
                f"Request '{request_id}' was not found."
            )

        row = connection.execute(
            """
            SELECT
                execution_id,
                request_id,
                action_type,
                idempotency_key,
                status,
                attempt_count,
                tool_response_json,
                created_at,
                updated_at
            FROM executions
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

    if row is None:
        raise RequestQueryNotFoundError(
            f"No execution record was found for request '{request_id}'."
        )

    execution_response = parse_json_field(
        row["tool_response_json"],
        "tool_response",
        dict,
        allow_none=True,
    )

    return {
        "execution_id": row["execution_id"],
        "request_id": row["request_id"],
        "action_type": row["action_type"],
        "idempotency_key": row["idempotency_key"],
        "status": row["status"],
        "attempt_count": row["attempt_count"],
        "tool_response": execution_response,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }

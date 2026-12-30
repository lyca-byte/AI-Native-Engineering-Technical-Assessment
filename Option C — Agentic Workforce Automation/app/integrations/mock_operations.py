
import os
from uuid import uuid4

from dotenv import load_dotenv

from app.services.policy_service import parse_idr_amount


load_dotenv()


class MockOperationError(Exception):
    """Base exception for mock operational integrations."""


class MockOperationValidationError(MockOperationError):
    """Raised when operational request data is invalid."""


class MockOperationFailureError(MockOperationError):
    """Raised when a mock operational system rejects an action."""


class MockOperationTimeoutError(MockOperationError):
    """Raised when a mock operational system response times out."""


def get_mock_integration_mode() -> str:
    """
    Read the mock integration mode from environment configuration.

    Supported modes:
        success
        failure
        timeout
    """
    mode = os.getenv(
        "MOCK_INTEGRATION_MODE",
        "success"
    ).strip().lower()

    if mode not in {"success", "failure", "timeout"}:
        raise MockOperationError(
            f"Unsupported mock integration mode: {mode}"
        )

    return mode


def validate_required_fields(data: dict, fields: list[str]) -> None:
    """Validate that required operational fields are present."""
    for field_name in fields:
        value = data.get(field_name)

        if value is None:
            raise MockOperationValidationError(
                f"Required field '{field_name}' is missing."
            )

        if isinstance(value, str) and not value.strip():
            raise MockOperationValidationError(
                f"Required field '{field_name}' cannot be empty."
            )


def execute_mock_operation(
    system_name: str,
    action: str,
    data: dict,
    mode: str | None = None,
) -> dict:
    """
    Simulate an operation in a downstream business system.

    The function does not connect to a real external service.

    In timeout mode, it raises a timeout exception to represent
    an operation whose external outcome cannot be confirmed.
    """
    selected_mode = (
        mode.strip().lower()
        if mode is not None
        else get_mock_integration_mode()
    )

    if selected_mode not in {"success", "failure", "timeout"}:
        raise MockOperationError(
            f"Unsupported mock integration mode: {selected_mode}"
        )

    if selected_mode == "failure":
        raise MockOperationFailureError(
            f"{system_name} rejected the operation '{action}'."
        )

    operation_result = {
        "success": True,
        "system": system_name,
        "action": action,
        "external_reference": str(uuid4()),
        "data": data,
    }

    if selected_mode == "timeout":
        raise MockOperationTimeoutError(
            f"{system_name} may have processed '{action}', "
            "but the response timed out."
        )

    return operation_result


def process_system_access(
    employee: str,
    system: str,
    access_level: str,
    justification: str,
    mode: str | None = None,
) -> dict:
    """Simulate granting system access through a mock IT system."""
    data = {
        "employee": employee,
        "system": system,
        "access_level": access_level,
        "justification": justification,
    }

    validate_required_fields(
        data,
        [
            "employee",
            "system",
            "access_level",
            "justification",
        ],
    )

    return execute_mock_operation(
        system_name="Mock IT System",
        action="grant_system_access",
        data=data,
        mode=mode,
    )


def process_leave_request(
    employee: str,
    leave_type: str,
    start_date: str,
    end_date: str,
    mode: str | None = None,
) -> dict:
    """Simulate recording an approved leave request through mock HR."""
    data = {
        "employee": employee,
        "leave_type": leave_type,
        "start_date": start_date,
        "end_date": end_date,
    }

    validate_required_fields(
        data,
        [
            "employee",
            "leave_type",
            "start_date",
            "end_date",
        ],
    )

    return execute_mock_operation(
        system_name="Mock HR System",
        action="record_leave_request",
        data=data,
        mode=mode,
    )


def process_equipment_request(
    employee: str,
    equipment: str,
    quantity: int,
    estimated_cost: str | int,
    justification: str,
    mode: str | None = None,
) -> dict:
    """Simulate processing an approved equipment request."""
    data = {
        "employee": employee,
        "equipment": equipment,
        "quantity": quantity,
        "estimated_cost": estimated_cost,
        "justification": justification,
    }

    validate_required_fields(
        data,
        [
            "employee",
            "equipment",
            "justification",
        ],
    )

    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
        raise MockOperationValidationError(
            "Equipment quantity must be a positive integer."
        )

    if isinstance(estimated_cost, bool):
        raise MockOperationValidationError(
            "Estimated cost must be a valid positive amount."
        )

    if not isinstance(estimated_cost, (str, int)):
        raise MockOperationValidationError(
            "Estimated cost must be a string or integer."
        )

    try:
        parse_idr_amount(estimated_cost)
    except Exception as error:
        raise MockOperationValidationError(
            "Estimated cost must be a valid positive IDR amount."
        ) from error

    return execute_mock_operation(
        system_name="Mock Procurement System",
        action="process_equipment_request",
        data=data,
        mode=mode,
    )

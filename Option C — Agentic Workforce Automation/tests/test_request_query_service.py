
import json

import pytest

from app.db import database
from app.services.request_query_service import (
    get_request_details,
    get_execution_details,
    RequestQueryNotFoundError,
    InvalidRequestDataError,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for request query tests."""
    database_path = tmp_path / "test_request_query.db"

    monkeypatch.setattr(
        database,
        "get_database_path",
        lambda: database_path,
    )

    database.initialize_database()

    timestamp = "2026-12-31T00:00:00+00:00"

    with database.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO employees (
                employee_id,
                full_name,
                role,
                is_active,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, 1, ?, ?)
            """,
            (
                "EMP001",
                "Andi Pratama",
                "Staff",
                timestamp,
                timestamp,
            ),
        )

        connection.execute(
            """
            INSERT INTO requests (
                request_id,
                submission_key,
                employee_id,
                description,
                category,
                extracted_data_json,
                validation_errors_json,
                required_approvers_json,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "REQ-QUERY-001",
                "SUBMISSION-001",
                "EMP001",
                "Please process an invoice payment.",
                "invoice_payment",
                json.dumps({
                    "vendor": "ABC Supplies",
                    "invoice_number": "INV-001",
                    "amount": "12500000",
                    "currency": "IDR",
                }),
                json.dumps({
                    "is_valid": True,
                    "missing_fields": [],
                    "errors": [],
                    "message": "Request data is valid.",
                }),
                json.dumps(["Finance Approver"]),
                "Approved",
                timestamp,
                timestamp,
            ),
        )

    return database_path


def test_get_request_details_success(test_database):
    """Request details should include its stored information."""
    result = get_request_details("REQ-QUERY-001")

    assert result["request_id"] == "REQ-QUERY-001"
    assert result["employee_id"] == "EMP001"
    assert result["employee_name"] == "Andi Pratama"
    assert result["category"] == "invoice_payment"
    assert result["status"] == "Approved"

    assert result["extracted_data"]["invoice_number"] == "INV-001"
    assert result["validation"]["is_valid"] is True
    assert result["required_approvers"] == ["Finance Approver"]


def test_get_request_details_missing_request(test_database):
    """A nonexistent request should raise a specific exception."""
    with pytest.raises(RequestQueryNotFoundError):
        get_request_details("REQ-NOT-FOUND")


def test_get_request_details_preserves_null_json_fields(test_database):
    """Unprocessed JSON fields should be returned as None."""
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE requests
            SET extracted_data_json = NULL,
                validation_errors_json = NULL,
                required_approvers_json = NULL
            WHERE request_id = ?
            """,
            ("REQ-QUERY-001",),
        )

    result = get_request_details("REQ-QUERY-001")

    assert result["extracted_data"] is None
    assert result["validation"] is None
    assert result["required_approvers"] is None


def test_get_request_details_invalid_json(test_database):
    """Invalid stored request JSON should raise an exception."""
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE requests
            SET extracted_data_json = ?
            WHERE request_id = ?
            """,
            ("{invalid-json}", "REQ-QUERY-001"),
        )

    with pytest.raises(InvalidRequestDataError):
        get_request_details("REQ-QUERY-001")


def test_get_request_details_invalid_approver_roles(test_database):
    """Approver roles must contain strings."""
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE requests
            SET required_approvers_json = ?
            WHERE request_id = ?
            """,
            (json.dumps(["Finance Approver", 123]), "REQ-QUERY-001"),
        )

    with pytest.raises(InvalidRequestDataError):
        get_request_details("REQ-QUERY-001")


def test_get_execution_details_success(test_database):
    """Execution details should return the persisted execution record."""
    timestamp = "2026-12-31T01:00:00+00:00"

    with database.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO executions (
                request_id,
                action_type,
                idempotency_key,
                status,
                attempt_count,
                tool_response_json,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "REQ-QUERY-001",
                "invoice_payment",
                "IDEMPOTENCY-001",
                "succeeded",
                1,
                json.dumps({
                    "success": True,
                    "outcome": "succeeded",
                }),
                timestamp,
                timestamp,
            ),
        )

    result = get_execution_details("REQ-QUERY-001")

    assert result["request_id"] == "REQ-QUERY-001"
    assert result["action_type"] == "invoice_payment"
    assert result["status"] == "succeeded"
    assert result["attempt_count"] == 1
    assert result["tool_response"]["success"] is True


def test_get_execution_details_missing_execution(test_database):
    """A request without an execution record should raise an exception."""
    with pytest.raises(RequestQueryNotFoundError):
        get_execution_details("REQ-QUERY-001")


def test_get_execution_details_missing_request(test_database):
    """An unknown request should raise a specific exception."""
    with pytest.raises(RequestQueryNotFoundError):
        get_execution_details("REQ-NOT-FOUND")


def test_get_execution_details_preserves_null_response(test_database):
    """An execution without a stored response should return None."""
    timestamp = "2026-12-31T01:00:00+00:00"

    with database.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO executions (
                request_id,
                action_type,
                idempotency_key,
                status,
                attempt_count,
                tool_response_json,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "REQ-QUERY-001",
                "invoice_payment",
                "IDEMPOTENCY-002",
                "pending",
                1,
                None,
                timestamp,
                timestamp,
            ),
        )

    result = get_execution_details("REQ-QUERY-001")

    assert result["status"] == "pending"
    assert result["tool_response"] is None


def test_get_execution_details_invalid_json(test_database):
    """Invalid execution response JSON should raise an exception."""
    timestamp = "2026-12-31T01:00:00+00:00"

    with database.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO executions (
                request_id,
                action_type,
                idempotency_key,
                status,
                attempt_count,
                tool_response_json,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "REQ-QUERY-001",
                "invoice_payment",
                "IDEMPOTENCY-003",
                "succeeded",
                1,
                "{invalid-json}",
                timestamp,
                timestamp,
            ),
        )

    with pytest.raises(InvalidRequestDataError):
        get_execution_details("REQ-QUERY-001")

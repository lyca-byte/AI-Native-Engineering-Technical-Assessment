
import pytest

from app.db import database
from app.services.request_list_service import (
    list_requests,
    InvalidRequestListParametersError,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for request list tests."""
    database_path = tmp_path / "test_request_list.db"

    monkeypatch.setattr(
        database,
        "get_database_path",
        lambda: database_path,
    )

    database.initialize_database()

    timestamp = "2026-12-31T00:00:00+00:00"

    employees = [
        ("EMP001", "Andi Pratama", "Staff"),
        ("EMP002", "Budi Santoso", "Staff"),
    ]

    with database.get_connection() as connection:
        connection.executemany(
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
            [
                (*employee, timestamp, timestamp)
                for employee in employees
            ],
        )

        requests = [
            (
                "REQ-001",
                "EMP001",
                "Please process an invoice payment.",
                "invoice_payment",
                "Pending Approval",
                "2026-12-31T01:00:00+00:00",
            ),
            (
                "REQ-002",
                "EMP002",
                "Please request system access.",
                "system_access",
                "Approved",
                "2026-12-31T02:00:00+00:00",
            ),
            (
                "REQ-003",
                "EMP001",
                "Please submit a leave request.",
                "leave_request",
                "Completed",
                "2026-12-31T03:00:00+00:00",
            ),
        ]

        connection.executemany(
            """
            INSERT INTO requests (
                request_id,
                employee_id,
                description,
                category,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    request_id,
                    employee_id,
                    description,
                    category,
                    status,
                    created_at,
                    created_at,
                )
                for (
                    request_id,
                    employee_id,
                    description,
                    category,
                    status,
                    created_at,
                ) in requests
            ],
        )

    return database_path


def test_list_requests_returns_all_records(test_database):
    """The service should return all requests with their employee names."""
    result = list_requests()

    assert result["total"] == 3
    assert len(result["items"]) == 3
    assert result["limit"] == 20
    assert result["offset"] == 0

    assert result["items"][0]["request_id"] == "REQ-003"
    assert result["items"][0]["employee_name"] == "Andi Pratama"


def test_list_requests_orders_newest_first(test_database):
    """Requests should be ordered by creation timestamp descending."""
    result = list_requests()

    request_ids = [
        item["request_id"]
        for item in result["items"]
    ]

    assert request_ids == [
        "REQ-003",
        "REQ-002",
        "REQ-001",
    ]


def test_list_requests_filters_by_status(test_database):
    """The service should filter requests by status."""
    result = list_requests(status="Pending Approval")

    assert result["total"] == 1
    assert result["items"][0]["request_id"] == "REQ-001"


def test_list_requests_filters_by_employee(test_database):
    """The service should filter requests by employee ID."""
    result = list_requests(employee_id="EMP001")

    assert result["total"] == 2

    assert {
        item["request_id"]
        for item in result["items"]
    } == {
        "REQ-001",
        "REQ-003",
    }


def test_list_requests_normalizes_employee_id(test_database):
    """Employee IDs should be normalized to uppercase."""
    result = list_requests(employee_id=" emp001 ")

    assert result["total"] == 2


def test_list_requests_combines_filters(test_database):
    """Status and employee filters should be applied together."""
    result = list_requests(
        status="Completed",
        employee_id="EMP001",
    )

    assert result["total"] == 1
    assert result["items"][0]["request_id"] == "REQ-003"


def test_list_requests_pagination(test_database):
    """Pagination should return only the requested page."""
    result = list_requests(
        limit=1,
        offset=1,
    )

    assert result["total"] == 3
    assert len(result["items"]) == 1
    assert result["items"][0]["request_id"] == "REQ-002"
    assert result["limit"] == 1
    assert result["offset"] == 1


def test_list_requests_returns_empty_result(test_database):
    """Filters without matching requests should return an empty list."""
    result = list_requests(status="Rejected")

    assert result["items"] == []
    assert result["total"] == 0


@pytest.mark.parametrize(
    "limit",
    [0, 101, -1, True, 1.5, "20"],
)
def test_list_requests_rejects_invalid_limit(test_database, limit):
    """Invalid page sizes should be rejected."""
    with pytest.raises(InvalidRequestListParametersError):
        list_requests(limit=limit)


@pytest.mark.parametrize(
    "offset",
    [-1, True, 1.5, "0"],
)
def test_list_requests_rejects_invalid_offset(test_database, offset):
    """Invalid pagination offsets should be rejected."""
    with pytest.raises(InvalidRequestListParametersError):
        list_requests(offset=offset)


@pytest.mark.parametrize(
    "status",
    ["", "   ", "Unknown Status", 123],
)
def test_list_requests_rejects_invalid_status(test_database, status):
    """Unsupported or invalid statuses should be rejected."""
    with pytest.raises(InvalidRequestListParametersError):
        list_requests(status=status)


@pytest.mark.parametrize(
    "employee_id",
    ["", "   ", 123],
)
def test_list_requests_rejects_invalid_employee_id(
    test_database,
    employee_id,
):
    """Invalid employee ID filters should be rejected."""
    with pytest.raises(InvalidRequestListParametersError):
        list_requests(employee_id=employee_id)

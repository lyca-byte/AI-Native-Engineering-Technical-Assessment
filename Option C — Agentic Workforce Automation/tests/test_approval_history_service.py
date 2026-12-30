
import pytest

from app.db import database
from app.services.approval_history_service import (
    get_approval_history,
    ApprovalHistoryRequestNotFoundError,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for approval history tests."""
    database_path = tmp_path / "test_approval_history.db"

    monkeypatch.setattr(
        database,
        "get_database_path",
        lambda: database_path,
    )

    database.initialize_database()

    timestamp = "2026-12-31T00:00:00+00:00"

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
                (
                    "EMP001",
                    "Andi Pratama",
                    "Staff",
                    timestamp,
                    timestamp,
                ),
                (
                    "EMP006",
                    "Farhan Akbar",
                    "Manager",
                    timestamp,
                    timestamp,
                ),
                (
                    "EMP007",
                    "Gita Maharani",
                    "Finance Approver",
                    timestamp,
                    timestamp,
                ),
            ],
        )

        connection.execute(
            """
            INSERT INTO requests (
                request_id,
                employee_id,
                description,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "REQ-001",
                "EMP001",
                "Purchase office equipment",
                "Approved",
                timestamp,
                timestamp,
            ),
        )

        connection.executemany(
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
            [
                (
                    "REQ-001",
                    "EMP006",
                    "approved",
                    "Approved by manager.",
                    "2026-12-31T01:00:00+00:00",
                ),
                (
                    "REQ-001",
                    "EMP007",
                    "approved",
                    "Budget verified.",
                    "2026-12-31T02:00:00+00:00",
                ),
            ],
        )

    return database_path


def test_get_approval_history_returns_all_decisions(test_database):
    """All recorded decisions should be returned."""
    result = get_approval_history("REQ-001")

    assert len(result) == 2


def test_get_approval_history_returns_approver_details(test_database):
    """Approval records should include employee details."""
    result = get_approval_history("REQ-001")

    assert result[0]["approver_employee_id"] == "EMP006"
    assert result[0]["approver_name"] == "Farhan Akbar"
    assert result[0]["approver_role"] == "Manager"


def test_get_approval_history_returns_comments_and_decisions(
    test_database,
):
    """Approval decisions and comments should be preserved."""
    result = get_approval_history("REQ-001")

    assert result[0]["decision"] == "approved"
    assert result[0]["comments"] == "Approved by manager."
    assert result[1]["comments"] == "Budget verified."


def test_get_approval_history_orders_chronologically(test_database):
    """Approval history should be ordered from oldest to newest."""
    result = get_approval_history("REQ-001")

    timestamps = [
        item["created_at"]
        for item in result
    ]

    assert timestamps == sorted(timestamps)


def test_get_approval_history_returns_empty_list_when_no_approvals(
    test_database,
):
    """Requests without approval records should return an empty list."""
    with database.get_connection() as connection:
        connection.execute(
            "DELETE FROM approvals WHERE request_id = ?",
            ("REQ-001",),
        )

    result = get_approval_history("REQ-001")

    assert result == []


def test_get_approval_history_raises_for_missing_request(test_database):
    """A nonexistent request should raise a specific exception."""
    with pytest.raises(ApprovalHistoryRequestNotFoundError):
        get_approval_history("REQ-999")


def test_get_approval_history_rejects_empty_request_id(test_database):
    """An empty request ID should be rejected."""
    with pytest.raises(ValueError):
        get_approval_history("   ")

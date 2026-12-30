
import json

import pytest

from app.db import database
from app.services.audit_service import (
    get_request_audit_history,
    AuditRequestNotFoundError,
    InvalidAuditDataError,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for audit service tests."""
    database_path = tmp_path / "test_audit.db"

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
                employee_id,
                description,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "REQ-AUDIT-001",
                "EMP001",
                "Please process an operational request.",
                "Pending Approval",
                timestamp,
                timestamp,
            ),
        )

    return database_path


def insert_audit_event(
    request_id,
    action,
    created_at,
    details=None,
    actor_employee_id="EMP001",
):
    """Insert an audit event into the isolated database."""
    with database.get_connection() as connection:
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
                f"EVENT-{action}-{created_at}",
                request_id,
                actor_employee_id,
                action,
                (
                    json.dumps(details)
                    if details is not None
                    else None
                ),
                created_at,
            ),
        )


def test_get_request_audit_history_success(test_database):
    """Audit history should return all events for the request."""
    insert_audit_event(
        "REQ-AUDIT-001",
        "request_submitted",
        "2026-12-31T01:00:00+00:00",
        {"status": "Submitted"},
    )

    insert_audit_event(
        "REQ-AUDIT-001",
        "request_processing_started",
        "2026-12-31T01:01:00+00:00",
        {"status": "Processing"},
    )

    history = get_request_audit_history(
        "REQ-AUDIT-001"
    )

    assert len(history) == 2

    assert history[0]["action"] == "request_submitted"
    assert history[1]["action"] == "request_processing_started"

    assert history[0]["details"] == {
        "status": "Submitted"
    }

    assert history[1]["details"] == {
        "status": "Processing"
    }


def test_audit_history_is_chronological(test_database):
    """Audit events should be returned from oldest to newest."""
    insert_audit_event(
        "REQ-AUDIT-001",
        "execution_succeeded",
        "2026-12-31T03:00:00+00:00",
    )

    insert_audit_event(
        "REQ-AUDIT-001",
        "request_submitted",
        "2026-12-31T01:00:00+00:00",
    )

    insert_audit_event(
        "REQ-AUDIT-001",
        "approval_submitted",
        "2026-12-31T02:00:00+00:00",
    )

    history = get_request_audit_history(
        "REQ-AUDIT-001"
    )

    assert [
        event["action"]
        for event in history
    ] == [
        "request_submitted",
        "approval_submitted",
        "execution_succeeded",
    ]


def test_audit_history_pagination(test_database):
    """Limit and offset should return the requested page."""
    for index in range(3):
        insert_audit_event(
            "REQ-AUDIT-001",
            f"event_{index}",
            f"2026-12-31T0{index + 1}:00:00+00:00",
        )

    first_page = get_request_audit_history(
        "REQ-AUDIT-001",
        limit=2,
        offset=0,
    )

    second_page = get_request_audit_history(
        "REQ-AUDIT-001",
        limit=2,
        offset=2,
    )

    assert len(first_page) == 2
    assert len(second_page) == 1

    assert first_page[0]["action"] == "event_0"
    assert first_page[1]["action"] == "event_1"
    assert second_page[0]["action"] == "event_2"


def test_audit_history_returns_empty_list(test_database):
    """A request without audit records should return an empty list."""
    history = get_request_audit_history(
        "REQ-AUDIT-001"
    )

    assert history == []


def test_audit_history_request_not_found(test_database):
    """A nonexistent request should raise a specific exception."""
    with pytest.raises(AuditRequestNotFoundError):
        get_request_audit_history(
            "REQ-NOT-FOUND"
        )


def test_audit_history_invalid_limit(test_database):
    """Limit must be between 1 and 100."""
    with pytest.raises(ValueError):
        get_request_audit_history(
            "REQ-AUDIT-001",
            limit=0,
        )

    with pytest.raises(ValueError):
        get_request_audit_history(
            "REQ-AUDIT-001",
            limit=101,
        )


def test_audit_history_invalid_offset(test_database):
    """Offset cannot be negative."""
    with pytest.raises(ValueError):
        get_request_audit_history(
            "REQ-AUDIT-001",
            offset=-1,
        )


def test_audit_history_invalid_json(test_database):
    """Invalid stored JSON should raise a specific exception."""
    with database.get_connection() as connection:
        connection.execute(
            """
            INSERT INTO audit_logs (
                event_id,
                request_id,
                action,
                details_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "EVENT-INVALID-JSON",
                "REQ-AUDIT-001",
                "test_invalid_json",
                "{invalid-json}",
                "2026-12-31T01:00:00+00:00",
            ),
        )

    with pytest.raises(InvalidAuditDataError):
        get_request_audit_history(
            "REQ-AUDIT-001"
        )


def test_audit_history_preserves_null_details(test_database):
    """Audit records without details should return None."""
    insert_audit_event(
        "REQ-AUDIT-001",
        "test_event_without_details",
        "2026-12-31T01:00:00+00:00",
        details=None,
    )

    history = get_request_audit_history(
        "REQ-AUDIT-001"
    )

    assert len(history) == 1
    assert history[0]["details"] is None

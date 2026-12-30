
import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.db import database


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for API tests."""
    database_path = tmp_path / "test_approval_history_api.db"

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
                "REQ-001",
                "EMP006",
                "approved",
                "Approved by manager.",
                timestamp,
            ),
        )

    return database_path


@pytest.fixture
def client(test_database):
    """Create a FastAPI test client."""
    return TestClient(app)


def test_get_approval_history_returns_200(client):
    """Existing request should return HTTP 200."""
    response = client.get(
        "/api/v1/requests/REQ-001/approvals"
    )

    assert response.status_code == 200


def test_get_approval_history_returns_expected_structure(client):
    """Response should contain request ID, count, and items."""
    response = client.get(
        "/api/v1/requests/REQ-001/approvals"
    )

    data = response.json()

    assert data["request_id"] == "REQ-001"
    assert data["count"] == 1
    assert len(data["items"]) == 1


def test_get_approval_history_returns_approver_details(client):
    """Response should include approver information."""
    response = client.get(
        "/api/v1/requests/REQ-001/approvals"
    )

    approval = response.json()["items"][0]

    assert approval["approver_employee_id"] == "EMP006"
    assert approval["approver_name"] == "Farhan Akbar"
    assert approval["approver_role"] == "Manager"


def test_get_approval_history_returns_decision_and_comments(client):
    """Response should preserve the approval decision and comments."""
    response = client.get(
        "/api/v1/requests/REQ-001/approvals"
    )

    approval = response.json()["items"][0]

    assert approval["decision"] == "approved"
    assert approval["comments"] == "Approved by manager."


def test_get_approval_history_returns_empty_list(client):
    """Existing request without approvals should return an empty list."""
    with database.get_connection() as connection:
        connection.execute(
            "DELETE FROM approvals WHERE request_id = ?",
            ("REQ-001",),
        )

    response = client.get(
        "/api/v1/requests/REQ-001/approvals"
    )

    assert response.status_code == 200
    assert response.json()["count"] == 0
    assert response.json()["items"] == []


def test_get_approval_history_returns_404_for_missing_request(client):
    """Nonexistent request should return HTTP 404."""
    response = client.get(
        "/api/v1/requests/REQ-999/approvals"
    )

    assert response.status_code == 404

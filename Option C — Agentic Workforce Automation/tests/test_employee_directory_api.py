
import pytest
from fastapi.testclient import TestClient

from app.db import database
from app.main import app


@pytest.fixture
def test_client(tmp_path, monkeypatch):
    """Create an isolated database and API client."""
    database_path = tmp_path / "test_employee_directory_api.db"

    monkeypatch.setattr(
        database,
        "get_database_path",
        lambda: database_path,
    )

    database.initialize_database()

    timestamp = "2026-12-31T00:00:00+00:00"

    employees = [
        ("EMP001", "Andi Pratama", "Staff", 1),
        ("EMP002", "Budi Santoso", "Staff", 1),
        ("EMP003", "Citra Lestari", "Staff", 0),
        ("EMP004", "Dimas Saputra", "Manager", 1),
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
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    employee_id,
                    full_name,
                    role,
                    is_active,
                    timestamp,
                    timestamp,
                )
                for (
                    employee_id,
                    full_name,
                    role,
                    is_active,
                ) in employees
            ],
        )

    return TestClient(app)


def test_get_active_employees_returns_200(test_client):
    """The employee directory endpoint should return HTTP 200."""
    response = test_client.get("/api/v1/employees")

    assert response.status_code == 200


def test_get_active_employees_returns_active_employees_only(test_client):
    """Inactive employees should not appear in the API response."""
    response = test_client.get("/api/v1/employees")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3

    employee_ids = [
        employee["employee_id"]
        for employee in data["items"]
    ]

    assert employee_ids == [
        "EMP001",
        "EMP002",
        "EMP004",
    ]

    assert "EMP003" not in employee_ids


def test_get_active_employees_returns_expected_fields(test_client):
    """Each employee should expose only the intended directory fields."""
    response = test_client.get("/api/v1/employees")

    assert response.status_code == 200

    data = response.json()

    assert data["items"][0] == {
        "employee_id": "EMP001",
        "full_name": "Andi Pratama",
        "role": "Staff",
    }

    assert set(data["items"][0].keys()) == {
        "employee_id",
        "full_name",
        "role",
    }


def test_get_active_employees_returns_empty_list_when_none_active(
    test_client,
):
    """The API should return an empty list when no employees are active."""
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE employees
            SET is_active = 0
            """
        )

    response = test_client.get("/api/v1/employees")

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 0,
    }


import pytest

from app.db import database
from app.services.employee_directory_service import (
    list_active_employees,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database for employee directory tests."""
    database_path = tmp_path / "test_employee_directory.db"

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
        ("EMP005", "Eka Putri", "Finance Approver", 0),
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

    return database_path


def test_list_active_employees_returns_active_only(test_database):
    """Inactive employees should not appear in the directory."""
    result = list_active_employees()

    employee_ids = [
        employee["employee_id"]
        for employee in result
    ]

    assert employee_ids == [
        "EMP001",
        "EMP002",
        "EMP004",
    ]


def test_list_active_employees_returns_expected_fields(test_database):
    """Each directory entry should contain the public employee fields."""
    result = list_active_employees()

    assert result[0] == {
        "employee_id": "EMP001",
        "full_name": "Andi Pratama",
        "role": "Staff",
    }


def test_list_active_employees_orders_by_name(test_database):
    """Active employees should be ordered alphabetically by name."""
    result = list_active_employees()

    names = [
        employee["full_name"]
        for employee in result
    ]

    assert names == [
        "Andi Pratama",
        "Budi Santoso",
        "Dimas Saputra",
    ]


def test_list_active_employees_includes_different_roles(test_database):
    """The directory should preserve each employee's actual role."""
    result = list_active_employees()

    roles = {
        employee["employee_id"]: employee["role"]
        for employee in result
    }

    assert roles["EMP001"] == "Staff"
    assert roles["EMP004"] == "Manager"


def test_list_active_employees_returns_empty_list_when_none_active(
    test_database,
):
    """An empty active directory should return an empty list."""
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE employees
            SET is_active = 0
            """
        )

    result = list_active_employees()

    assert result == []

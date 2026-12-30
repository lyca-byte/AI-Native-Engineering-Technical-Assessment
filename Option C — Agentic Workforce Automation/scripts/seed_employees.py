
from datetime import datetime, timezone

from dotenv import load_dotenv

from app.db.database import get_connection


EMPLOYEES = [
    ("EMP001", "Andi Pratama", "Staff"),
    ("EMP002", "Budi Santoso", "Staff"),
    ("EMP003", "Citra Lestari", "Staff"),
    ("EMP004", "Dimas Saputra", "Staff"),
    ("EMP005", "Eka Putri", "Staff"),
    ("EMP006", "Farhan Akbar", "Manager"),
    ("EMP007", "Gita Maharani", "Finance Approver"),
    ("EMP008", "Hendra Wijaya", "IT Admin"),
]


def seed_employees() -> int:
    """
    Insert or update the synthetic employee directory.

    Existing employee active status is preserved during updates.
    """
    timestamp = datetime.now(timezone.utc).isoformat()

    employee_records = [
        (
            employee_id,
            full_name,
            role,
            timestamp,
            timestamp,
        )
        for employee_id, full_name, role in EMPLOYEES
    ]

    with get_connection() as connection:
        connection.executemany(
            """
            INSERT INTO employees (
                employee_id,
                full_name,
                role,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(employee_id)
            DO UPDATE SET
                full_name = excluded.full_name,
                role = excluded.role,
                updated_at = excluded.updated_at
            """,
            employee_records,
        )

        result = connection.execute(
            "SELECT COUNT(*) AS total FROM employees"
        ).fetchone()

    return result["total"]


def main() -> None:
    """Seed the employee directory."""
    load_dotenv()

    print("Seeding OpsFlow AI employee directory...")

    total = seed_employees()

    print(f"Employee directory seeded successfully.")
    print(f"Total employees in database: {total}")


if __name__ == "__main__":
    main()

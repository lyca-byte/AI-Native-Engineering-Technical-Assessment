
from app.db.database import get_connection


def list_active_employees() -> list[dict]:
    """
    Retrieve all active employees from the employee directory.

    Returns:
        A list of employee dictionaries containing:
        - employee_id
        - full_name
        - role

    Results are ordered alphabetically by employee name.
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                employee_id,
                full_name,
                role
            FROM employees
            WHERE is_active = 1
            ORDER BY
                full_name ASC,
                employee_id ASC
            """
        ).fetchall()

    return [dict(row) for row in rows]

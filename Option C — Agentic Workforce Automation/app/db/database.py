
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def get_database_path() -> Path:
    """
    Resolve the SQLite database path from DATABASE_URL.

    Example:
        sqlite:///./data/opsflow.db
    """
    database_url = os.getenv(
        "DATABASE_URL",
        "sqlite:///./data/opsflow.db"
    )

    prefix = "sqlite:///"

    if not database_url.startswith(prefix):
        raise ValueError(
            "Only SQLite database URLs are supported."
        )

    database_path = database_url[len(prefix):]

    if not database_path:
        raise ValueError(
            "DATABASE_URL does not contain a database path."
        )

    path = Path(database_path)

    if not path.is_absolute():
        path = Path.cwd() / path

    return path.resolve()


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """
    Create and manage a SQLite database connection.

    The connection is automatically committed when successful,
    rolled back when an exception occurs, and closed afterward.
    """
    database_path = get_database_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        database_path,
        timeout=30
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    """
    Create all application tables if they do not already exist.
    """
    schema = """
    CREATE TABLE IF NOT EXISTS employees (
        employee_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,

        role TEXT NOT NULL CHECK (
            role IN (
                'Staff',
                'Manager',
                'Finance Approver',
                'IT Admin'
            )
        ),

        is_active INTEGER NOT NULL DEFAULT 1 CHECK (
            is_active IN (0, 1)
        ),

        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS requests (
        request_id TEXT PRIMARY KEY,
        submission_key TEXT UNIQUE,
        employee_id TEXT NOT NULL,
        description TEXT NOT NULL,
        document_ref TEXT,

        category TEXT CHECK (
            category IS NULL OR category IN (
                'invoice_payment',
                'system_access',
                'leave_request',
                'equipment_request'
            )
        ),

        extracted_data_json TEXT,
        validation_errors_json TEXT,
        required_approvers_json TEXT,

        status TEXT NOT NULL DEFAULT 'Submitted' CHECK (
            status IN (
                'Submitted',
                'Processing',
                'Needs Clarification',
                'Pending Approval',
                'Rejected',
                'Approved',
                'Executing',
                'Completed',
                'Failed',
                'Cancelled',
                'Reconciliation Required'
            )
        ),

        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS approvals (
        approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id TEXT NOT NULL,
        approver_employee_id TEXT NOT NULL,

        decision TEXT NOT NULL CHECK (
            decision IN ('approved', 'rejected')
        ),

        comments TEXT,
        created_at TEXT NOT NULL,

        FOREIGN KEY (request_id)
            REFERENCES requests(request_id)
            ON DELETE RESTRICT,

        UNIQUE (request_id, approver_employee_id)
    );

    CREATE TABLE IF NOT EXISTS executions (
        execution_id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id TEXT NOT NULL,
        action_type TEXT NOT NULL,
        idempotency_key TEXT NOT NULL UNIQUE,

        status TEXT NOT NULL DEFAULT 'pending' CHECK (
            status IN (
                'pending',
                'succeeded',
                'failed',
                'unknown'
            )
        ),

        attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (
            attempt_count >= 0
        ),

        tool_response_json TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,

        FOREIGN KEY (request_id)
            REFERENCES requests(request_id)
            ON DELETE RESTRICT,

        UNIQUE (request_id, action_type)
    );

    CREATE TABLE IF NOT EXISTS mock_erp_payments (
        payment_id TEXT PRIMARY KEY,
        request_id TEXT NOT NULL UNIQUE,
        invoice_number TEXT NOT NULL,
        vendor TEXT NOT NULL,
        amount INTEGER NOT NULL CHECK (amount > 0),
        currency TEXT NOT NULL CHECK (currency = 'IDR'),
        idempotency_key TEXT NOT NULL UNIQUE,

        status TEXT NOT NULL DEFAULT 'paid' CHECK (
            status IN ('paid')
        ),

        created_at TEXT NOT NULL,

        FOREIGN KEY (request_id)
            REFERENCES requests(request_id)
            ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS audit_logs (
        audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT NOT NULL UNIQUE,
        request_id TEXT,

        actor_employee_id TEXT,
        action TEXT NOT NULL,
        details_json TEXT,

        created_at TEXT NOT NULL,

        FOREIGN KEY (request_id)
            REFERENCES requests(request_id)
            ON DELETE RESTRICT
    );

    CREATE INDEX IF NOT EXISTS idx_requests_status
        ON requests(status);

    CREATE INDEX IF NOT EXISTS idx_requests_employee
        ON requests(employee_id);

    CREATE INDEX IF NOT EXISTS idx_approvals_request
        ON approvals(request_id);

    CREATE INDEX IF NOT EXISTS idx_executions_request
        ON executions(request_id);

    CREATE INDEX IF NOT EXISTS idx_audit_request
        ON audit_logs(request_id);

    CREATE INDEX IF NOT EXISTS idx_audit_created_at
        ON audit_logs(created_at);

    CREATE INDEX IF NOT EXISTS idx_employees_role
        ON employees(role);

    CREATE INDEX IF NOT EXISTS idx_employees_active
        ON employees(is_active);

    CREATE INDEX IF NOT EXISTS idx_mock_erp_invoice
        ON mock_erp_payments(invoice_number);
    """

    with get_connection() as connection:
        connection.executescript(schema)


def check_database_connection() -> bool:
    """
    Verify that the database is accessible.
    """
    with get_connection() as connection:
        result = connection.execute(
            "SELECT 1"
        ).fetchone()

    return result is not None


def get_table_names() -> list[str]:
    """
    Return the names of application tables in the database.
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        ).fetchall()

    return [row["name"] for row in rows]


def serialize_json(data: object) -> str:
    """
    Convert Python data into JSON text for SQLite storage.
    """
    return json.dumps(
        data,
        ensure_ascii=False,
        default=str
    )

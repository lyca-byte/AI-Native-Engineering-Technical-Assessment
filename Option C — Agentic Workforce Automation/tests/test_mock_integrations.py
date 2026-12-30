
import pytest

from app.db import database
from app.integrations import mock_erp
from app.integrations import mock_operations


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database with one synthetic request."""
    database_path = tmp_path / "test_integrations.db"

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
                "REQ-TEST-001",
                "EMP001",
                "Test integration request",
                "Approved",
                timestamp,
                timestamp,
            ),
        )

    return database_path


def get_payment_count(request_id):
    """Count persisted ERP payments for a request."""
    with database.get_connection() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM mock_erp_payments
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

    return row["total"]


def get_payment(request_id):
    """Retrieve a persisted ERP payment."""
    with database.get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM mock_erp_payments
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

    return dict(row) if row else None


def process_test_payment(
    mode="success",
    request_id="REQ-TEST-001",
    invoice_number="INV-TEST-001",
    vendor="ABC Supplies",
    amount="12,500,000",
    currency="IDR",
    idempotency_key="idem-test-001",
):
    """Call the mock ERP using consistent test payment data."""
    return mock_erp.process_invoice_payment(
        request_id=request_id,
        invoice_number=invoice_number,
        vendor=vendor,
        amount=amount,
        currency=currency,
        idempotency_key=idempotency_key,
        mode=mode,
    )


def test_erp_success_persists_payment(test_database):
    """A successful ERP operation should persist one payment."""
    result = process_test_payment()

    assert result["success"] is True
    assert result["already_processed"] is False
    assert result["payment"]["request_id"] == "REQ-TEST-001"
    assert result["payment"]["invoice_number"] == "INV-TEST-001"
    assert result["payment"]["vendor"] == "ABC Supplies"
    assert result["payment"]["amount"] == 12_500_000
    assert result["payment"]["currency"] == "IDR"
    assert result["payment"]["status"] == "paid"

    assert get_payment_count("REQ-TEST-001") == 1


def test_erp_duplicate_call_does_not_create_second_payment(
    test_database,
):
    """Repeating the same operation must return the existing payment."""
    first_result = process_test_payment()
    second_result = process_test_payment()

    assert first_result["success"] is True
    assert first_result["already_processed"] is False

    assert second_result["success"] is True
    assert second_result["already_processed"] is True

    assert (
        first_result["payment"]["payment_id"]
        == second_result["payment"]["payment_id"]
    )

    assert get_payment_count("REQ-TEST-001") == 1


def test_erp_timeout_persists_payment_before_raising(
    test_database,
):
    """A timeout may occur after the payment has been persisted."""
    with pytest.raises(mock_erp.MockERPTimeoutError):
        process_test_payment(mode="timeout")

    payment = get_payment("REQ-TEST-001")

    assert payment is not None
    assert payment["status"] == "paid"
    assert payment["amount"] == 12_500_000

    assert get_payment_count("REQ-TEST-001") == 1


def test_erp_existing_payment_can_be_found_after_timeout(
    test_database,
):
    """
    A repeated adapter call after timeout should find the existing payment.

    This tests adapter-level idempotency and reconciliation behavior.
    It does not mean the execution service should automatically retry
    an execution with an unknown outcome.
    """
    with pytest.raises(mock_erp.MockERPTimeoutError):
        process_test_payment(mode="timeout")

    result = process_test_payment(mode="success")

    assert result["success"] is True
    assert result["already_processed"] is True
    assert result["payment"]["status"] == "paid"

    assert get_payment_count("REQ-TEST-001") == 1


def test_erp_failure_does_not_persist_payment(test_database):
    """An explicit ERP failure should occur before persistence."""
    with pytest.raises(mock_erp.MockERPFailureError):
        process_test_payment(mode="failure")

    assert get_payment_count("REQ-TEST-001") == 0


def test_erp_rejects_conflicting_payment_data(test_database):
    """The same request ID cannot represent different payment data."""
    process_test_payment()

    with pytest.raises(mock_erp.MockERPConflictError):
        process_test_payment(
            invoice_number="INV-DIFFERENT",
        )

    assert get_payment_count("REQ-TEST-001") == 1


@pytest.mark.parametrize(
    ("amount", "currency"),
    [
        ("invalid", "IDR"),
        ("-1000", "IDR"),
        ("0", "IDR"),
        ("100000", "USD"),
        ("100000", ""),
    ],
)
def test_erp_rejects_invalid_payment_data(
    test_database,
    amount,
    currency,
):
    """Invalid amounts and unsupported currencies must be rejected."""
    with pytest.raises(mock_erp.MockERPValidationError):
        process_test_payment(
            amount=amount,
            currency=currency,
        )

    assert get_payment_count("REQ-TEST-001") == 0


@pytest.mark.parametrize(
    ("operation", "kwargs"),
    [
        (
            mock_operations.process_system_access,
            {
                "employee": "Andi Pratama",
                "system": "ERP",
                "access_level": "Read Only",
                "justification": "Required for work.",
            },
        ),
        (
            mock_operations.process_leave_request,
            {
                "employee": "Andi Pratama",
                "leave_type": "Annual Leave",
                "start_date": "2027-01-10",
                "end_date": "2027-01-12",
            },
        ),
        (
            mock_operations.process_equipment_request,
            {
                "employee": "Andi Pratama",
                "equipment": "Laptop",
                "quantity": 1,
                "estimated_cost": "15,000,000",
                "justification": "Required for development work.",
            },
        ),
    ],
)
def test_mock_operations_success(
    test_database,
    operation,
    kwargs,
):
    """IT, HR, and Procurement should return successful mock results."""
    result = operation(**kwargs, mode="success")

    assert result["success"] is True
    assert result["system"].startswith("Mock ")
    assert result["external_reference"]
    assert result["data"] == kwargs


@pytest.mark.parametrize(
    ("operation", "kwargs"),
    [
        (
            mock_operations.process_system_access,
            {
                "employee": "Andi Pratama",
                "system": "ERP",
                "access_level": "Read Only",
                "justification": "Required for work.",
            },
        ),
        (
            mock_operations.process_leave_request,
            {
                "employee": "Andi Pratama",
                "leave_type": "Annual Leave",
                "start_date": "2027-01-10",
                "end_date": "2027-01-12",
            },
        ),
        (
            mock_operations.process_equipment_request,
            {
                "employee": "Andi Pratama",
                "equipment": "Laptop",
                "quantity": 1,
                "estimated_cost": "15,000,000",
                "justification": "Required for development work.",
            },
        ),
    ],
)
def test_mock_operations_failure(
    test_database,
    operation,
    kwargs,
):
    """IT, HR, and Procurement failures should raise an exception."""
    with pytest.raises(
        mock_operations.MockOperationFailureError
    ):
        operation(**kwargs, mode="failure")


@pytest.mark.parametrize(
    ("operation", "kwargs"),
    [
        (
            mock_operations.process_system_access,
            {
                "employee": "Andi Pratama",
                "system": "ERP",
                "access_level": "Read Only",
                "justification": "Required for work.",
            },
        ),
        (
            mock_operations.process_leave_request,
            {
                "employee": "Andi Pratama",
                "leave_type": "Annual Leave",
                "start_date": "2027-01-10",
                "end_date": "2027-01-12",
            },
        ),
        (
            mock_operations.process_equipment_request,
            {
                "employee": "Andi Pratama",
                "equipment": "Laptop",
                "quantity": 1,
                "estimated_cost": "15,000,000",
                "justification": "Required for development work.",
            },
        ),
    ],
)
def test_mock_operations_timeout(
    test_database,
    operation,
    kwargs,
):
    """IT, HR, and Procurement timeouts should raise an exception."""
    with pytest.raises(
        mock_operations.MockOperationTimeoutError
    ):
        operation(**kwargs, mode="timeout")


def test_system_access_rejects_empty_required_field(test_database):
    """System access must reject missing employee information."""
    with pytest.raises(
        mock_operations.MockOperationValidationError
    ):
        mock_operations.process_system_access(
            employee="",
            system="ERP",
            access_level="Read Only",
            justification="Required for work.",
            mode="success",
        )


def test_leave_request_rejects_empty_date(test_database):
    """Leave requests must include both date fields."""
    with pytest.raises(
        mock_operations.MockOperationValidationError
    ):
        mock_operations.process_leave_request(
            employee="Andi Pratama",
            leave_type="Annual Leave",
            start_date="",
            end_date="2027-01-12",
            mode="success",
        )


@pytest.mark.parametrize(
    ("quantity", "estimated_cost"),
    [
        (0, "15,000,000"),
        (-1, "15,000,000"),
        (True, "15,000,000"),
        (1, ""),
        (1, -100),
        (1, True),
    ],
)
def test_equipment_request_rejects_invalid_values(
    test_database,
    quantity,
    estimated_cost,
):
    """Equipment requests must have valid quantity and estimated cost."""
    with pytest.raises(
        mock_operations.MockOperationValidationError
    ):
        mock_operations.process_equipment_request(
            employee="Andi Pratama",
            equipment="Laptop",
            quantity=quantity,
            estimated_cost=estimated_cost,
            justification="Required for development work.",
            mode="success",
        )


def test_mock_erp_rejects_unsupported_mode(test_database):
    """ERP must reject unsupported integration modes."""
    with pytest.raises(mock_erp.MockERPError):
        process_test_payment(mode="invalid")


def test_mock_operations_rejects_unsupported_mode(test_database):
    """Operational integrations must reject unsupported modes."""
    with pytest.raises(mock_operations.MockOperationError):
        mock_operations.process_system_access(
            employee="Andi Pratama",
            system="ERP",
            access_level="Read Only",
            justification="Required for work.",
            mode="invalid",
        )

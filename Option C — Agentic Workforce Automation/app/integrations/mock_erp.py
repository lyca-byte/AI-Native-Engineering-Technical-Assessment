
import os
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv

from app.db.database import get_connection
from app.services.policy_service import parse_idr_amount


load_dotenv()


class MockERPError(Exception):
    """Base exception for mock ERP integration errors."""


class MockERPValidationError(MockERPError):
    """Raised when payment data is invalid."""


class MockERPFailureError(MockERPError):
    """Raised when the mock ERP explicitly rejects a payment."""


class MockERPTimeoutError(MockERPError):
    """Raised when the mock ERP response times out."""


class MockERPConflictError(MockERPError):
    """Raised when an idempotency key is reused with different data."""


def get_current_timestamp() -> str:
    """Return the current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def get_mock_integration_mode() -> str:
    """
    Read the mock integration mode from environment configuration.

    Supported modes:
        success
        failure
        timeout
    """
    mode = os.getenv(
        "MOCK_INTEGRATION_MODE",
        "success"
    ).strip().lower()

    supported_modes = {
        "success",
        "failure",
        "timeout",
    }

    if mode not in supported_modes:
        raise MockERPError(
            f"Unsupported mock integration mode: {mode}"
        )

    return mode


def validate_payment_data(
    request_id: str,
    invoice_number: str,
    vendor: str,
    amount: int | str,
    currency: str,
    idempotency_key: str,
) -> int:
    """
    Validate invoice payment data and return normalized IDR amount.
    """
    required_fields = {
        "request_id": request_id,
        "invoice_number": invoice_number,
        "vendor": vendor,
        "idempotency_key": idempotency_key,
    }

    for field_name, value in required_fields.items():
        if not isinstance(value, str) or not value.strip():
            raise MockERPValidationError(
                f"{field_name} cannot be empty."
            )

    if not isinstance(currency, str) or currency.strip().upper() != "IDR":
        raise MockERPValidationError(
            "Mock ERP currently supports IDR payments only."
        )

    try:
        normalized_amount = parse_idr_amount(amount)
    except Exception as error:
        raise MockERPValidationError(
            "Payment amount must be a valid positive IDR amount."
        ) from error

    return normalized_amount


def find_existing_payment(
    request_id: str,
    idempotency_key: str,
) -> dict | None:
    """
    Find an existing payment by request ID or idempotency key.

    A payment is considered a duplicate if either identifier
    already exists.
    """
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                payment_id,
                request_id,
                invoice_number,
                vendor,
                amount,
                currency,
                idempotency_key,
                status,
                created_at
            FROM mock_erp_payments
            WHERE request_id = ?
               OR idempotency_key = ?
            """,
            (request_id, idempotency_key),
        ).fetchone()

    return dict(row) if row is not None else None


def record_payment(
    request_id: str,
    invoice_number: str,
    vendor: str,
    amount: int,
    idempotency_key: str,
) -> dict:
    """
    Persist a successful invoice payment in the mock ERP database.

    The unique request ID and idempotency key prevent duplicate
    payment records.
    """
    timestamp = get_current_timestamp()
    payment_id = str(uuid4())

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO mock_erp_payments (
                payment_id,
                request_id,
                invoice_number,
                vendor,
                amount,
                currency,
                idempotency_key,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payment_id,
                request_id,
                invoice_number.strip(),
                vendor.strip(),
                amount,
                "IDR",
                idempotency_key.strip(),
                "paid",
                timestamp,
            ),
        )

        row = connection.execute(
            """
            SELECT
                payment_id,
                request_id,
                invoice_number,
                vendor,
                amount,
                currency,
                idempotency_key,
                status,
                created_at
            FROM mock_erp_payments
            WHERE payment_id = ?
            """,
            (payment_id,),
        ).fetchone()

    return dict(row)


def process_invoice_payment(
    request_id: str,
    invoice_number: str,
    vendor: str,
    amount: int | str,
    currency: str,
    idempotency_key: str,
    mode: str | None = None,
) -> dict:
    """
    Simulate invoice payment through a mock ERP integration.

    Processing behavior:
    1. Validate the payment data.
    2. Check for an existing payment.
    3. Return the existing payment if the operation was already
       processed with the same data.
    4. Simulate an explicit failure when configured.
    5. Persist the payment for success or timeout mode.
    6. Raise a timeout after persistence in timeout mode.

    A repeated call with the same idempotency key will not create
    another payment record.
    """
    normalized_amount = validate_payment_data(
        request_id=request_id,
        invoice_number=invoice_number,
        vendor=vendor,
        amount=amount,
        currency=currency,
        idempotency_key=idempotency_key,
    )

    selected_mode = (
        mode.strip().lower()
        if mode is not None
        else get_mock_integration_mode()
    )

    if selected_mode not in {"success", "failure", "timeout"}:
        raise MockERPError(
            f"Unsupported mock integration mode: {selected_mode}"
        )

    existing_payment = find_existing_payment(
        request_id=request_id,
        idempotency_key=idempotency_key,
    )

    if existing_payment is not None:
        same_operation = (
            existing_payment["request_id"] == request_id
            and existing_payment["idempotency_key"] == idempotency_key
            and existing_payment["invoice_number"] == invoice_number.strip()
            and existing_payment["vendor"] == vendor.strip()
            and existing_payment["amount"] == normalized_amount
            and existing_payment["currency"] == currency.strip().upper()
        )

        if not same_operation:
            raise MockERPConflictError(
                "An existing payment uses this request ID or "
                "idempotency key with different payment data."
            )

        return {
            "success": True,
            "already_processed": True,
            "message": "Payment was already recorded. No duplicate was created.",
            "payment": existing_payment,
        }

    if selected_mode == "failure":
        raise MockERPFailureError(
            "Mock ERP rejected the payment before processing."
        )

    payment = record_payment(
        request_id=request_id,
        invoice_number=invoice_number,
        vendor=vendor,
        amount=normalized_amount,
        idempotency_key=idempotency_key,
    )

    if selected_mode == "timeout":
        raise MockERPTimeoutError(
            "Mock ERP payment may have succeeded, but the response timed out."
        )

    return {
        "success": True,
        "already_processed": False,
        "message": "Invoice payment recorded successfully.",
        "payment": payment,
    }

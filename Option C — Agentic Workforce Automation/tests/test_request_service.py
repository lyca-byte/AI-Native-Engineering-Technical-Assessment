
import json

import pytest

from app.db import database
from app.schemas.classification import ClassificationResult
from app.schemas.request import RequestSubmission
from app.services import request_service
from app.services.classification_service import ClassificationServiceError


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """
    Create an isolated temporary database for each test.
    """
    database_path = tmp_path / "test_opsflow.db"

    monkeypatch.setattr(
        database,
        "get_database_path",
        lambda: database_path,
    )

    database.initialize_database()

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
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "EMP001",
                "Andi Pratama",
                "Staff",
                1,
                "2026-12-31T00:00:00+00:00",
                "2026-12-31T00:00:00+00:00",
            ),
        )

    return database_path


@pytest.fixture
def valid_classification():
    """
    Return a valid invoice payment classification.
    """
    return ClassificationResult(
        category="invoice_payment",
        confidence=0.95,
        extracted_data={
            "vendor": "ABC Supplies",
            "invoice_number": "INV-001",
            "amount": "12,500,000",
            "currency": "IDR",
            "due_date": "2027-01-15",
        },
    )


def get_request_record(request_id):
    """
    Retrieve a request record from the test database.
    """
    with database.get_connection() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

    return dict(row) if row else None


def count_requests():
    """
    Return the total number of stored requests.
    """
    with database.get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS total FROM requests"
        ).fetchone()

    return row["total"]


def test_submit_valid_request(
    test_database,
    monkeypatch,
    valid_classification,
):
    """
    A valid request should be routed to the required approver.
    """
    monkeypatch.setattr(
        request_service,
        "classify_request",
        lambda description: valid_classification,
    )

    submission = RequestSubmission(
        employee_id="EMP001",
        description=(
            "Please pay invoice INV-001 for ABC Supplies "
            "amounting to IDR 12,500,000."
        ),
        submission_key="test-valid-001",
    )

    result = request_service.submit_request(submission)

    assert result.status == "Pending Approval"
    assert result.employee_id == "EMP001"

    record = get_request_record(result.request_id)

    assert record is not None
    assert record["category"] == "invoice_payment"
    assert record["status"] == "Pending Approval"
    assert record["extracted_data_json"] is not None

    required_approvers = json.loads(
        record["required_approvers_json"]
    )

    assert required_approvers == ["Finance Approver"]
    assert count_requests() == 1


def test_submit_request_needs_clarification(
    test_database,
    monkeypatch,
):
    """
    An incomplete extraction should require clarification.
    """
    incomplete_classification = ClassificationResult(
        category="invoice_payment",
        confidence=0.90,
        extracted_data={
            "vendor": "ABC Supplies",
            "invoice_number": "INV-002",
            "currency": "IDR",
            "due_date": "2027-01-15",
        },
    )

    monkeypatch.setattr(
        request_service,
        "classify_request",
        lambda description: incomplete_classification,
    )

    submission = RequestSubmission(
        employee_id="EMP001",
        description="Please process invoice INV-002 for ABC Supplies.",
        submission_key="test-incomplete-001",
    )

    result = request_service.submit_request(submission)

    assert result.status == "Needs Clarification"

    record = get_request_record(result.request_id)

    assert record is not None
    assert record["status"] == "Needs Clarification"
    assert record["required_approvers_json"] == "[]"
    assert count_requests() == 1


def test_classification_failure_keeps_request(
    test_database,
    monkeypatch,
):
    """
    A classification failure should not delete the submitted request.
    """
    def raise_classification_error(description):
        raise ClassificationServiceError(
            "Simulated Gemini failure."
        )

    monkeypatch.setattr(
        request_service,
        "classify_request",
        raise_classification_error,
    )

    submission = RequestSubmission(
        employee_id="EMP001",
        description="Please process invoice INV-003 for ABC Supplies.",
        submission_key="test-failure-001",
    )

    result = request_service.submit_request(submission)

    assert result.status == "Failed"

    record = get_request_record(result.request_id)

    assert record is not None
    assert record["status"] == "Failed"
    assert count_requests() == 1


def test_duplicate_submission_returns_existing_request(
    test_database,
    monkeypatch,
    valid_classification,
):
    """
    Reusing the same key and payload should not create another request.
    """
    classification_calls = []

    def fake_classify(description):
        classification_calls.append(description)
        return valid_classification

    monkeypatch.setattr(
        request_service,
        "classify_request",
        fake_classify,
    )

    submission = RequestSubmission(
        employee_id="EMP001",
        description="Please process invoice INV-004 for ABC Supplies.",
        submission_key="test-duplicate-001",
    )

    first_result = request_service.submit_request(submission)
    second_result = request_service.submit_request(submission)

    assert first_result.request_id == second_result.request_id
    assert second_result.status == first_result.status
    assert count_requests() == 1
    assert len(classification_calls) == 1


def test_submission_key_conflict_is_rejected(
    test_database,
    monkeypatch,
    valid_classification,
):
    """
    Reusing a key for different request data should raise a conflict.
    """
    monkeypatch.setattr(
        request_service,
        "classify_request",
        lambda description: valid_classification,
    )

    first_submission = RequestSubmission(
        employee_id="EMP001",
        description="Please process invoice INV-005 for ABC Supplies.",
        submission_key="test-conflict-001",
    )

    second_submission = RequestSubmission(
        employee_id="EMP001",
        description="Please request a laptop for office work.",
        submission_key="test-conflict-001",
    )

    request_service.submit_request(first_submission)

    with pytest.raises(request_service.SubmissionConflictError):
        request_service.submit_request(second_submission)

    assert count_requests() == 1

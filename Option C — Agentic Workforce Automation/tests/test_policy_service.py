
import pytest

from app.services.policy_service import (
    APPROVAL_THRESHOLD_IDR,
    PolicyEvaluationError,
    determine_required_approvers,
    parse_idr_amount,
)


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("12500000", 12_500_000),
        ("12,500,000", 12_500_000),
        ("12.500.000", 12_500_000),
        ("12 500 000", 12_500_000),
        (10_000_000, 10_000_000),
        ("1,000", 1_000),
    ],
)
def test_parse_valid_idr_amount(amount, expected):
    """Valid IDR amounts should be converted into integers."""
    assert parse_idr_amount(amount) == expected


@pytest.mark.parametrize(
    "amount",
    [
        "12,50,000",
        "12.500,00",
        "12,500.000",
        "0",
        "-100000",
        "",
        " ",
        "abc",
        "1.5",
        None,
        0,
        -100,
        12.5,
        True,
    ],
)
def test_parse_invalid_idr_amount(amount):
    """Invalid monetary amounts should raise a policy error."""
    with pytest.raises(PolicyEvaluationError):
        parse_idr_amount(amount)


def test_approval_threshold_is_ten_million():
    """The configured approval threshold should be IDR 10 million."""
    assert APPROVAL_THRESHOLD_IDR == 10_000_000


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("5.000.000", ["Manager"]),
        ("10.000.000", ["Manager"]),
        ("10.000.001", ["Finance Approver"]),
        ("12.500.000", ["Finance Approver"]),
    ],
)
def test_invoice_approval_routing(amount, expected):
    """Invoice approvers should depend on the IDR threshold."""
    result = determine_required_approvers(
        "invoice_payment",
        {
            "amount": amount,
            "currency": "IDR",
        },
    )

    assert result == expected


def test_invoice_rejects_non_idr_currency():
    """Non-IDR invoices should not use the IDR approval threshold."""
    with pytest.raises(PolicyEvaluationError):
        determine_required_approvers(
            "invoice_payment",
            {
                "amount": "12.500.000",
                "currency": "USD",
            },
        )


@pytest.mark.parametrize(
    ("category", "extracted_data", "expected"),
    [
        (
            "system_access",
            {},
            ["IT Admin"],
        ),
        (
            "leave_request",
            {},
            ["Manager"],
        ),
        (
            "equipment_request",
            {"estimated_cost": "5.000.000"},
            ["Manager"],
        ),
        (
            "equipment_request",
            {"estimated_cost": "10.000.000"},
            ["Manager"],
        ),
        (
            "equipment_request",
            {"estimated_cost": "12.500.000"},
            ["Manager", "Finance Approver"],
        ),
    ],
)
def test_non_invoice_approval_routing(
    category,
    extracted_data,
    expected,
):
    """Non-invoice categories should follow their configured policies."""
    result = determine_required_approvers(
        category,
        extracted_data,
    )

    assert result == expected


def test_unsupported_category_is_rejected():
    """Unknown request categories should not receive an approval route."""
    with pytest.raises(PolicyEvaluationError):
        determine_required_approvers(
            "unknown_category",
            {},
        )


def test_equipment_rejects_invalid_estimated_cost():
    """Equipment requests with invalid costs should not be routed."""
    with pytest.raises(PolicyEvaluationError):
        determine_required_approvers(
            "equipment_request",
            {"estimated_cost": "invalid"},
        )

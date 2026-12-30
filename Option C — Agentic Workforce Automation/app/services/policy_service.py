
import re


APPROVAL_THRESHOLD_IDR = 10_000_000

APPROVER_ROLES = {
    "manager": "Manager",
    "finance": "Finance Approver",
    "it_admin": "IT Admin",
}


class PolicyEvaluationError(Exception):
    """Raised when a request cannot be evaluated by company policy."""


def parse_idr_amount(amount: str | int) -> int:
    """
    Parse an IDR amount into a positive integer.

    Supported examples:
        12500000
        "12500000"
        "12,500,000"
        "12.500.000"
        "12 500 000"

    Thousands separators must be consistent.
    Decimal and ambiguous formats are rejected.
    """
    if isinstance(amount, bool):
        raise PolicyEvaluationError(
            "Boolean values are not valid monetary amounts."
        )

    if isinstance(amount, int):
        normalized_amount = amount

    elif isinstance(amount, str):
        value = amount.strip()

        if not value:
            raise PolicyEvaluationError(
                "Monetary amount cannot be empty."
            )

        valid_format = re.fullmatch(
    r"\d+|\d{1,3}(?P<sep>[,. ])\d{3}(?:(?P=sep)\d{3})*",
    value,
)

        # Explicitly validate consistent thousands separators.
        if not valid_format:
            raise PolicyEvaluationError(
                "Invalid IDR amount format."
            )

        normalized_amount = int(
            value.replace(",", "").replace(".", "").replace(" ", "")
        )

    else:
        raise PolicyEvaluationError(
            "Monetary amount must be an integer or string."
        )

    if normalized_amount <= 0:
        raise PolicyEvaluationError(
            "Monetary amount must be greater than zero."
        )

    return normalized_amount


def validate_idr_currency(currency: str | None) -> None:
    """Ensure the request uses IDR for threshold-based policy evaluation."""
    if currency is None or currency.strip().upper() != "IDR":
        raise PolicyEvaluationError(
            "Only IDR requests are supported by the current approval policy."
        )


def determine_required_approvers(
    category: str,
    extracted_data: dict,
) -> list[str]:
    """
    Determine required approver roles using deterministic rules.
    """
    if category == "invoice_payment":
        validate_idr_currency(extracted_data.get("currency"))

        amount = parse_idr_amount(extracted_data.get("amount"))

        if amount <= APPROVAL_THRESHOLD_IDR:
            return [APPROVER_ROLES["manager"]]

        return [APPROVER_ROLES["finance"]]

    if category == "system_access":
        return [APPROVER_ROLES["it_admin"]]

    if category == "leave_request":
        return [APPROVER_ROLES["manager"]]

    if category == "equipment_request":
        estimated_cost = parse_idr_amount(
            extracted_data.get("estimated_cost")
        )

        if estimated_cost <= APPROVAL_THRESHOLD_IDR:
            return [APPROVER_ROLES["manager"]]

        return [
            APPROVER_ROLES["manager"],
            APPROVER_ROLES["finance"],
        ]

    raise PolicyEvaluationError(
        f"Unsupported request category: {category}"
    )

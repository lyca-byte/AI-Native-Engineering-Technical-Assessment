
from datetime import date

from app.schemas.classification import ClassificationResult
from app.schemas.validation import RequestValidationResult


REQUIRED_FIELDS = {
    "invoice_payment": [
        "vendor",
        "invoice_number",
        "amount",
        "currency",
        "due_date",
    ],
    "system_access": [
        "employee",
        "system",
        "access_level",
        "justification",
    ],
    "leave_request": [
        "employee",
        "leave_type",
        "start_date",
        "end_date",
    ],
    "equipment_request": [
        "employee",
        "equipment",
        "quantity",
        "estimated_cost",
        "justification",
    ],
}


def validate_date_field(
    field_name: str,
    value: str | None,
    errors: list[str],
) -> None:
    """
    Validate that a date field uses ISO format YYYY-MM-DD.
    """
    if value is None:
        return

    try:
        date.fromisoformat(value)
    except ValueError:
        errors.append(
            f"{field_name} must use YYYY-MM-DD format."
        )


def validate_request(
    classification: ClassificationResult,
) -> RequestValidationResult:
    """
    Validate extracted request data using deterministic Python rules.

    This function does not use an LLM and does not make approval
    or policy decisions.
    """
    category = classification.category
    extracted_data = classification.extracted_data

    required_fields = REQUIRED_FIELDS[category]

    missing_fields = []

    for field_name in required_fields:
        value = getattr(extracted_data, field_name)

        if value is None:
            missing_fields.append(field_name)
        elif isinstance(value, str) and not value.strip():
            missing_fields.append(field_name)

    errors = []

    # Validate invoice amount.
    if category == "invoice_payment":
        amount = extracted_data.amount

        if amount is not None:
            normalized_amount = (
                amount.replace(",", "")
                .replace(".", "")
                .replace(" ", "")
            )

            if not normalized_amount.isdigit():
                errors.append(
                    "Invoice amount must contain numeric digits "
                    "and valid thousands separators."
                )
            elif int(normalized_amount) <= 0:
                errors.append(
                    "Invoice amount must be greater than zero."
                )

        validate_date_field(
            "due_date",
            extracted_data.due_date,
            errors,
        )

    # Validate leave dates.
    elif category == "leave_request":
        validate_date_field(
            "start_date",
            extracted_data.start_date,
            errors,
        )

        validate_date_field(
            "end_date",
            extracted_data.end_date,
            errors,
        )

        if extracted_data.start_date and extracted_data.end_date:
            try:
                start = date.fromisoformat(
                    extracted_data.start_date
                )
                end = date.fromisoformat(
                    extracted_data.end_date
                )

                if end < start:
                    errors.append(
                        "End date cannot be earlier than start date."
                    )
            except ValueError:
                pass

    # Validate equipment quantity and estimated cost.
    elif category == "equipment_request":
        quantity = extracted_data.quantity

        if quantity is not None and quantity < 1:
            errors.append(
                "Equipment quantity must be at least one."
            )

        estimated_cost = extracted_data.estimated_cost

        if estimated_cost is not None:
            normalized_cost = (
                estimated_cost.replace(",", "")
                .replace(".", "")
                .replace(" ", "")
            )

            if not normalized_cost.isdigit():
                errors.append(
                    "Estimated cost must contain numeric digits."
                )
            elif int(normalized_cost) <= 0:
                errors.append(
                    "Estimated cost must be greater than zero."
                )

    is_valid = not missing_fields and not errors

    if missing_fields:
        message = "Request requires clarification."

    elif errors:
        message = "Request contains invalid field values."

    else:
        message = "Request data is valid."

    return RequestValidationResult(
        is_valid=is_valid,
        missing_fields=missing_fields,
        errors=errors,
        message=message,
    )

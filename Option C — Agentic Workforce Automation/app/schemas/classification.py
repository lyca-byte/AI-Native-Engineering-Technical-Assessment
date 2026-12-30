
from typing import Literal

from pydantic import BaseModel, Field


RequestCategory = Literal[
    "invoice_payment",
    "system_access",
    "leave_request",
    "equipment_request",
]


class ExtractedRequestData(BaseModel):
    """
    Structured information extracted from an operational request.
    """

    # Invoice payment fields
    vendor: str | None = None
    invoice_number: str | None = None
    amount: str | None = None
    currency: str | None = None
    due_date: str | None = None

    # System access fields
    employee: str | None = None
    system: str | None = None
    access_level: str | None = None

    # Leave request fields
    employee: str | None = None
    leave_type: str | None = None
    start_date: str | None = None
    end_date: str | None = None

    # Equipment request fields
    equipment: str | None = None
    quantity: int | None = Field(default=None, ge=1)
    estimated_cost: str | None = None

    # Shared field
    justification: str | None = None


class ClassificationResult(BaseModel):
    """
    Expected structured output from the Gemini classification process.
    """

    category: RequestCategory = Field(
        description="The operational request category."
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model confidence in the selected category."
    )

    extracted_data: ExtractedRequestData = Field(
        description="Structured information extracted from the request."
    )

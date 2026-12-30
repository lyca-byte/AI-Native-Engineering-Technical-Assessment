
from pydantic import BaseModel, Field


class RequestValidationResult(BaseModel):
    """
    Result of deterministic request validation.
    """

    is_valid: bool

    missing_fields: list[str] = Field(
        default_factory=list,
        description="Required fields that are missing from the request."
    )

    errors: list[str] = Field(
        default_factory=list,
        description="Validation errors found in the extracted data."
    )

    message: str

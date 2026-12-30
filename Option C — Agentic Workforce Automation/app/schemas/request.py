
from pydantic import BaseModel, Field, field_validator


class RequestSubmission(BaseModel):
    """
    Schema for a new operational request submitted by an employee.
    """

    employee_id: str = Field(
        ...,
        min_length=1,
        max_length=20,
        description="Employee identifier from the employee directory."
    )

    description: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="Natural-language description of the operational request."
    )

    submission_key: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description=(
            "Optional client-generated key used to prevent duplicate "
            "request submissions."
        )
    )

    @field_validator("employee_id", "description")
    @classmethod
    def strip_string_values(cls, value: str) -> str:
        """
        Remove leading and trailing whitespace.
        """
        return value.strip()

    @field_validator("employee_id")
    @classmethod
    def validate_employee_id(cls, value: str) -> str:
        """
        Reject employee identifiers containing only whitespace.
        """
        if not value:
            raise ValueError("Employee ID cannot be empty.")

        return value

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        """
        Reject descriptions containing only whitespace.
        """
        if not value:
            raise ValueError("Request description cannot be empty.")

        return value

    @field_validator("submission_key")
    @classmethod
    def validate_submission_key(
        cls,
        value: str | None,
    ) -> str | None:
        """
        Normalize an optional submission key and reject blank values.
        """
        if value is None:
            return None

        normalized_value = value.strip()

        if not normalized_value:
            raise ValueError("Submission key cannot be empty.")

        return normalized_value


class RequestSubmissionResponse(BaseModel):
    """
    Response returned after a request is successfully submitted.
    """

    request_id: str
    employee_id: str
    status: str
    message: str

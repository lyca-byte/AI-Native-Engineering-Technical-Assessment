
from typing import Literal

from pydantic import BaseModel, Field, field_validator


ApprovalDecision = Literal["approved", "rejected"]


class ApprovalSubmission(BaseModel):
    """
    Schema for an employee submitting an approval decision.
    """

    approver_employee_id: str = Field(
        ...,
        min_length=1,
        max_length=20,
        description="Employee identifier of the person submitting the decision."
    )

    decision: ApprovalDecision = Field(
        ...,
        description="Approval decision: approved or rejected."
    )

    comments: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional comments explaining the approval decision."
    )

    @field_validator("approver_employee_id")
    @classmethod
    def validate_approver_employee_id(cls, value: str) -> str:
        """
        Normalize the approver employee ID and reject blank values.
        """
        normalized_value = value.strip().upper()

        if not normalized_value:
            raise ValueError("Approver employee ID cannot be empty.")

        return normalized_value

    @field_validator("comments")
    @classmethod
    def normalize_comments(cls, value: str | None) -> str | None:
        """
        Normalize optional approval comments.
        """
        if value is None:
            return None

        normalized_value = value.strip()

        return normalized_value or None


class ApprovalResponse(BaseModel):
    """
    Response returned after an approval decision is processed.
    """

    request_id: str
    approver_employee_id: str
    decision: ApprovalDecision
    status: str
    message: str
    pending_approvers: list[str] = Field(
        default_factory=list,
        description="Approver roles that have not completed their approval."
    )

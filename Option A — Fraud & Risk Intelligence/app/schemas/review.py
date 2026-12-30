
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


ReviewOutcome = Literal[
    "confirmed_fraud",
    "confirmed_legitimate",
    "inconclusive",
]


class ReviewCreateRequest(BaseModel):
    """Request body for submitting an analyst investigation review."""

    outcome: ReviewOutcome
    analyst_note: str | None = Field(default=None, max_length=1000)

    @field_validator("analyst_note", mode="before")
    @classmethod
    def normalize_analyst_note(cls, value):
        """Trim whitespace and convert empty notes to None."""

        if isinstance(value, str):
            normalized_value = value.strip()
            return normalized_value or None

        return value


class ReviewResponse(BaseModel):
    """Stored analyst investigation review."""

    review_id: str
    customer_id: str
    outcome: ReviewOutcome
    analyst_note: str | None = None
    review_timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class CustomerReviewHistoryResponse(BaseModel):
    """Previous analyst investigation reviews for one customer."""

    customer_id: str
    total: int
    reviews: list[ReviewResponse]

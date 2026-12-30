
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


ReviewOutcome = Literal[
    "confirmed_fraud",
    "confirmed_legitimate",
    "inconclusive",
]


class ReviewCreateRequest(BaseModel):
    """Request body for submitting an analyst investigation review."""

    outcome: ReviewOutcome
    analyst_note: str | None = None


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

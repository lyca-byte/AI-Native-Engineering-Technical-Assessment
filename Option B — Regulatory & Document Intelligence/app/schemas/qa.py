
from typing import Literal

from pydantic import BaseModel, Field


class QARequest(BaseModel):
    role: Literal[
        "viewer",
        "analyst",
        "compliance_officer",
    ]
    question: str = Field(
        min_length=1,
        max_length=1000,
    )


class QASourceResponse(BaseModel):
    document_id: str
    section_ref: str
    wording: str
    deadline: str | None


class QAResponseSchema(BaseModel):
    answer: str
    sources: list[QASourceResponse]

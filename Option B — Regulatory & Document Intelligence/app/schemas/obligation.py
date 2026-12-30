
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ObligationSchema(BaseModel):
    """
    Structured representation of an obligation extracted
    from a compliance document.
    """

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    document_id: str = Field(
        min_length=1,
        description="ID of the source document.",
    )

    section_ref: str = Field(
        min_length=1,
        description="Numbered section reference in the source document.",
    )

    obligation_type: Literal[
        "requirement",
        "prohibition",
    ] = Field(
        description="Whether the obligation requires or prohibits an action.",
    )

    wording: str = Field(
        min_length=1,
        description="Exact obligation wording from the source document.",
    )

    deadline: str | None = Field(
        default=None,
        description="Deadline or time requirement stated in the source.",
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score of the extraction.",
    )

    uncertainty: str | None = Field(
        default=None,
        description="Explanation of ambiguity or uncertainty, if any.",
    )

    source_start_offset: int = Field(
        ge=0,
        description="Inclusive start offset in the original document.",
    )

    source_end_offset: int = Field(
        gt=0,
        description="Exclusive end offset in the original document.",
    )

    @model_validator(mode="after")
    def validate_source_offsets(self):
        """
        Ensure that the source range has a valid length.
        """

        if self.source_end_offset <= self.source_start_offset:
            raise ValueError(
                "source_end_offset must be greater than "
                "source_start_offset."
            )

        return self

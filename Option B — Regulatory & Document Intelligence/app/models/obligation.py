
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.document import Document


class Obligation(Base):
    """
    Database model representing an extracted compliance obligation.
    """

    __tablename__ = "obligations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    document_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("documents.document_id"),
        nullable=False,
        index=True,
    )

    section_ref: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    obligation_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    wording: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    deadline: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    uncertainty: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    source_start_offset: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    source_end_offset: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    document: Mapped[Document] = relationship(
        back_populates="obligations",
    )

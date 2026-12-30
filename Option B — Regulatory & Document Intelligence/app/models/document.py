
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.obligation import Obligation


class Document(Base):
    """
    Database model representing an ingested compliance document.
    """

    __tablename__ = "documents"

    document_id: Mapped[str] = mapped_column(
        String(50),
        primary_key=True,
    )

    source_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    access_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    document_metadata: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    obligations: Mapped[list[Obligation]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )

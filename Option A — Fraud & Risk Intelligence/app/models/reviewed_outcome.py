
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class ReviewedOutcome(Base):
    __tablename__ = "reviewed_outcomes"

    review_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
    )

    customer_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("customer_profiles.customer_id"),
        nullable=False,
        index=True,
    )

    review_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    outcome: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    analyst_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    customer: Mapped["CustomerProfile"] = relationship(
        back_populates="reviewed_outcomes",
    )

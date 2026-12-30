
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class InvestigationReview(Base):
    """Stores analyst investigation results separately from evaluation labels."""

    __tablename__ = "investigation_reviews"

    __table_args__ = (
        Index(
            "ix_investigation_reviews_customer_timestamp",
            "customer_id",
            "review_timestamp",
        ),
    )

    review_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    customer_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("customer_profiles.customer_id"),
        nullable=False,
        index=True,
    )

    outcome: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    analyst_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    review_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class CustomerFeature(Base):
    """Store point-in-time behavioral feature snapshots."""

    __tablename__ = "customer_features"

    __table_args__ = (
        UniqueConstraint(
            "customer_id",
            "as_of",
            "feature_pipeline_version",
            name="uq_customer_feature_snapshot",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    customer_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("customer_profiles.customer_id"),
        nullable=False,
        index=True,
    )

    as_of: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    feature_pipeline_version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    features: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    feature_status: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

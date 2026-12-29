
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class CustomerProfile(Base):
    __tablename__ = "customer_profiles"

    customer_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
    )

    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    phone_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    registration_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    account_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    legacy_blocked: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    login_events: Mapped[list["LoginEvent"]] = relationship(
        back_populates="customer",
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="customer",
    )

    reviewed_outcomes: Mapped[list["ReviewedOutcome"]] = relationship(
        back_populates="customer",
    )

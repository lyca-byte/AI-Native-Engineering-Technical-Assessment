
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Transaction(Base):
    __tablename__ = "transactions"

    transaction_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
    )

    customer_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("customer_profiles.customer_id"),
        nullable=False,
        index=True,
    )

    device_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("devices.device_id"),
        nullable=False,
        index=True,
    )

    transaction_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    transaction_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    transaction_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    merchant_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    customer: Mapped["CustomerProfile"] = relationship(
        back_populates="transactions",
    )

    device: Mapped["Device"] = relationship(
        back_populates="transactions",
    )

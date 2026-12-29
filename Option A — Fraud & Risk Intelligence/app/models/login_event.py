
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class LoginEvent(Base):
    __tablename__ = "login_events"

    event_id: Mapped[str] = mapped_column(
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

    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    ip_address: Mapped[str] = mapped_column(
        String(45),
        nullable=False,
    )

    location: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    login_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    customer: Mapped["CustomerProfile"] = relationship(
        back_populates="login_events",
    )

    device: Mapped["Device"] = relationship(
        back_populates="login_events",
    )

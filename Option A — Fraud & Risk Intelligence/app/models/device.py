
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Device(Base):
    __tablename__ = "devices"

    device_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
    )

    device_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    operating_system: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    browser: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    login_events: Mapped[list["LoginEvent"]] = relationship(
        back_populates="device",
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="device",
    )

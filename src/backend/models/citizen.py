"""Citizen (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.credentials import Credentials
    from models.municipality import Municipality


class IseeBand(enum.Enum):
    """ISEE band declared by the citizen (RF_GCI_12); labels in `docs/conventions.md` 2.2."""

    LOW = "LOW"
    LOWER_MIDDLE = "LOWER_MIDDLE"
    UPPER_MIDDLE = "UPPER_MIDDLE"
    HIGH = "HIGH"


class Citizen(db.Model):
    """Citizen account, grouped by its municipality."""

    __tablename__ = "citizen"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(255))
    last_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    isee_band: Mapped[IseeBand | None] = mapped_column(Enum(IseeBand, name="isee_band"))
    municipality_id: Mapped[int] = mapped_column(ForeignKey("municipality.id"))
    credentials_id: Mapped[int] = mapped_column(ForeignKey("credentials.id"), unique=True)

    credentials: Mapped[Credentials] = relationship()
    municipality: Mapped[Municipality] = relationship(back_populates="citizens")

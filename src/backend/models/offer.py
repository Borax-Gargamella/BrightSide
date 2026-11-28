"""Offer of an installer for a lot (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum, Float, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.installer import Installer
    from models.lot import Lot


class OfferStatus(enum.Enum):
    """States of an offer (UC_GI_2: it can be modified or withdrawn until the deadline)."""

    SUBMITTED = "SUBMITTED"
    WITHDRAWN = "WITHDRAWN"


class Offer(db.Model):
    """Offer submitted by an installer for a lot; one offer per installer and lot."""

    __tablename__ = "offer"
    __table_args__ = (UniqueConstraint("lot_id", "installer_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    price_per_kwp: Mapped[float] = mapped_column(Float)
    warranty_years: Mapped[int] = mapped_column(Integer)
    installation_days: Mapped[int] = mapped_column(Integer)
    status: Mapped[OfferStatus] = mapped_column(Enum(OfferStatus, name="offer_status"))
    lot_id: Mapped[int] = mapped_column(ForeignKey("lot.id"))
    installer_id: Mapped[int] = mapped_column(ForeignKey("installer.id"))

    lot: Mapped[Lot] = relationship(back_populates="offers")
    installer: Mapped[Installer] = relationship()

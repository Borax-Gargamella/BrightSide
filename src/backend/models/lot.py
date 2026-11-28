"""Lot of a campaign (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime
import enum
from typing import TYPE_CHECKING

from sqlalchemy import Date, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.associations import lot_package

if TYPE_CHECKING:
    from models.campaign import Campaign
    from models.offer import Offer
    from models.package import Package


class LotStatus(enum.Enum):
    """Whether installers can still submit offers for the lot (UC_GI_2)."""

    OPEN = "OPEN"
    CLOSED = "CLOSED"


class Lot(db.Model):
    """Territorial group of enrolled citizens inside a campaign."""

    __tablename__ = "lot"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    member_count: Mapped[int] = mapped_column(Integer)
    total_power_kwp: Mapped[float] = mapped_column(Float)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    status: Mapped[LotStatus] = mapped_column(Enum(LotStatus, name="lot_status"))
    offers_closing_date: Mapped[datetime.date] = mapped_column(Date)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaign.id"))

    campaign: Mapped[Campaign] = relationship(back_populates="lots")
    packages: Mapped[list[Package]] = relationship(secondary=lot_package)
    offers: Mapped[list[Offer]] = relationship(back_populates="lot")

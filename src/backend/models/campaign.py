"""Group-purchase campaign of a municipality (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime
import enum
from typing import TYPE_CHECKING

from sqlalchemy import Date, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.associations import campaign_package

if TYPE_CHECKING:
    from models.enrollment import Enrollment
    from models.lot import Lot
    from models.municipality import Municipality
    from models.package import Package


class CampaignStatus(enum.Enum):
    """States of the `Campaign` statechart."""

    SCHEDULED = "SCHEDULED"
    OPEN = "OPEN"
    CANCELLED = "CANCELLED"
    CLOSED = "CLOSED"


class Campaign(db.Model):
    """Campaign published by a municipality, with the packages it admits and its lots."""

    __tablename__ = "campaign"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    opening_date: Mapped[datetime.date] = mapped_column(Date)
    closing_date: Mapped[datetime.date] = mapped_column(Date)
    min_enrollments: Mapped[int] = mapped_column(Integer)
    status: Mapped[CampaignStatus] = mapped_column(Enum(CampaignStatus, name="campaign_status"))
    municipality_id: Mapped[int] = mapped_column(ForeignKey("municipality.id"))

    municipality: Mapped[Municipality] = relationship()
    packages: Mapped[list[Package]] = relationship(secondary=campaign_package)
    lots: Mapped[list[Lot]] = relationship(back_populates="campaign")
    enrollments: Mapped[list[Enrollment]] = relationship(back_populates="campaign")

"""Energy sheet of a property (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.citizen import Citizen
    from models.property import Property


class EnergySheet(db.Model):
    """Technical sheet generated from a property, linked to the property and the citizen."""

    __tablename__ = "energy_sheet"

    id: Mapped[int] = mapped_column(primary_key=True)
    generation_date: Mapped[datetime.date] = mapped_column(Date)
    system_size: Mapped[float] = mapped_column(Float)
    battery_benefit: Mapped[str | None] = mapped_column(Text)
    incentives: Mapped[str | None] = mapped_column(Text)
    rec_zone: Mapped[str | None] = mapped_column(String(255))
    property_id: Mapped[int] = mapped_column(ForeignKey("property.id"))
    citizen_id: Mapped[int] = mapped_column(ForeignKey("citizen.id"))

    property: Mapped[Property] = relationship(back_populates="energy_sheets")
    citizen: Mapped[Citizen] = relationship()

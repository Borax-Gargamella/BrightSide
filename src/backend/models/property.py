"""Property of a citizen (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.citizen import Citizen
    from models.energy_sheet import EnergySheet


class Property(db.Model):
    """Home registered by a citizen, with its technical and consumption data.

    The technical data may be incomplete until the citizen fills them in (UC_GCI_15, 2.a1).
    `latitude` and `longitude` are saved after the first geocoding (SDD 3.3).
    """

    __tablename__ = "property"

    id: Mapped[int] = mapped_column(primary_key=True)
    address: Mapped[str] = mapped_column(String(255))
    roof_type: Mapped[str | None] = mapped_column(String(64))
    roof_orientation: Mapped[str | None] = mapped_column(String(64))
    available_area: Mapped[float | None] = mapped_column(Float)
    contracted_power: Mapped[float | None] = mapped_column(Float)
    annual_consumption: Mapped[float | None] = mapped_column(Float)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    citizen_id: Mapped[int] = mapped_column(ForeignKey("citizen.id"))

    citizen: Mapped[Citizen] = relationship()
    energy_sheets: Mapped[list[EnergySheet]] = relationship(back_populates="property")

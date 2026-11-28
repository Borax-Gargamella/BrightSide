"""Enrollment of a citizen in a campaign (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime
import enum
from typing import TYPE_CHECKING

from sqlalchemy import Date, Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.campaign import Campaign
    from models.citizen import Citizen
    from models.energy_sheet import EnergySheet
    from models.lot import Lot
    from models.package import Package


class EnrollmentStatus(enum.Enum):
    """States of an enrollment."""

    ACTIVE = "ACTIVE"
    WITHDRAWN = "WITHDRAWN"


class Enrollment(db.Model):
    """A citizen joins a campaign with one package and sends an energy sheet (SC_GCI_15).

    The lot is assigned later, when the enrollments are grouped.
    """

    __tablename__ = "enrollment"

    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_date: Mapped[datetime.date] = mapped_column(Date)
    status: Mapped[EnrollmentStatus] = mapped_column(
        Enum(EnrollmentStatus, name="enrollment_status")
    )
    citizen_id: Mapped[int] = mapped_column(ForeignKey("citizen.id"))
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaign.id"))
    package_id: Mapped[int] = mapped_column(ForeignKey("package.id"))
    energy_sheet_id: Mapped[int | None] = mapped_column(ForeignKey("energy_sheet.id"))
    lot_id: Mapped[int | None] = mapped_column(ForeignKey("lot.id"))

    citizen: Mapped[Citizen] = relationship()
    campaign: Mapped[Campaign] = relationship(back_populates="enrollments")
    package: Mapped[Package] = relationship()
    energy_sheet: Mapped[EnergySheet | None] = relationship()
    lot: Mapped[Lot | None] = relationship()

"""Installer company (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.credentials import Credentials
    from models.region import Region


class Installer(db.Model):
    """Installer company registered by a region (UC_GR_4)."""

    __tablename__ = "installer"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_name: Mapped[str] = mapped_column(String(255))
    vat_number: Mapped[str] = mapped_column(String(32), unique=True)
    certified_email: Mapped[str] = mapped_column(String(255))
    contact_person: Mapped[str] = mapped_column(String(255))
    operating_area: Mapped[str] = mapped_column(String(255))
    region_id: Mapped[int] = mapped_column(ForeignKey("region.id"))
    credentials_id: Mapped[int] = mapped_column(ForeignKey("credentials.id"), unique=True)

    credentials: Mapped[Credentials] = relationship()
    region: Mapped[Region] = relationship(back_populates="installers")

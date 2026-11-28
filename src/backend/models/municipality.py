"""Municipality (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.citizen import Citizen
    from models.credentials import Credentials
    from models.region import Region


class Municipality(db.Model):
    """Municipality account, registered and managed by a region; it groups citizens."""

    __tablename__ = "municipality"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    province: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255))
    region_id: Mapped[int] = mapped_column(ForeignKey("region.id"))
    credentials_id: Mapped[int] = mapped_column(ForeignKey("credentials.id"), unique=True)

    credentials: Mapped[Credentials] = relationship()
    region: Mapped[Region] = relationship(back_populates="municipalities")
    citizens: Mapped[list[Citizen]] = relationship(back_populates="municipality")

"""Region (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.credentials import Credentials
    from models.installer import Installer
    from models.municipality import Municipality


class Region(db.Model):
    """Region account: it registers municipalities and installers."""

    __tablename__ = "region"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255))
    credentials_id: Mapped[int] = mapped_column(ForeignKey("credentials.id"), unique=True)

    credentials: Mapped[Credentials] = relationship()
    municipalities: Mapped[list[Municipality]] = relationship(back_populates="region")
    installers: Mapped[list[Installer]] = relationship(back_populates="region")

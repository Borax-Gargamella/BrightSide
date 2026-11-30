"""Package that a campaign admits and a lot requires (`docs/conventions.md` section 2.2)."""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db


class Package(db.Model):
    """Selectable package, for example "Solo impianto" or "Impianto + batteria"."""

    __tablename__ = "package"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    description: Mapped[str] = mapped_column(Text)

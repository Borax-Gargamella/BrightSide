"""Office contact shown by the assistant (`docs/conventions.md` section 2.2)."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db


class OfficeContact(db.Model):
    """Office the citizen can contact when the assistant cannot answer (UC_AI_1)."""

    __tablename__ = "office_contact"

    id: Mapped[int] = mapped_column(primary_key=True)
    office: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(32))

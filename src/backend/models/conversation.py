"""Conversation with the assistant (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.question import Question


class Conversation(db.Model):
    """Conversation opened from a screen, or from the help icon of a field (UC_AI_1).

    It stores no data that identifies the citizen (`RNF_LE_5`).
    """

    __tablename__ = "conversation"

    id: Mapped[int] = mapped_column(primary_key=True)
    screen: Mapped[str] = mapped_column(String(255))
    source_field: Mapped[str | None] = mapped_column(String(255))
    started_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))

    questions: Mapped[list[Question]] = relationship(back_populates="conversation")

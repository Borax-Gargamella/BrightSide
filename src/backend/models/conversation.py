"""Conversation with the assistant (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.question import Question


class Conversation(db.Model):
    """Conversation opened from a screen, or from the help icon of a field (UC_AI_1).

    It stores no data that identifies the citizen (`RNF_LE_5`): one conversation per user,
    found again by `owner_key`, the HMAC of the user id, which is never stored itself.

    The warnings, the block and the hourly limit live here because cleaning up the
    conversation does not reset them.
    """

    __tablename__ = "conversation"

    id: Mapped[int] = mapped_column(primary_key=True)
    screen: Mapped[str] = mapped_column(String(255))
    source_field: Mapped[str | None] = mapped_column(String(255))
    started_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    owner_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    warnings: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    blocked_until: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
    rate_window_start: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
    rate_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    questions: Mapped[list[Question]] = relationship(back_populates="conversation")

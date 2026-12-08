"""Question asked to the assistant (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime
import enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.answer import Answer
    from models.conversation import Conversation

MAX_QUESTION_LENGTH = 1000


class QuestionCategory(enum.Enum):
    """Category assigned by `QuestionClassifier` (UC_AI_1)."""

    IN_SCOPE = "IN_SCOPE"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    PERSONAL_ESTIMATE = "PERSONAL_ESTIMATE"


class Question(db.Model):
    """Question of a conversation, with its validation result and category."""

    __tablename__ = "question"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(String(MAX_QUESTION_LENGTH))
    validation_result: Mapped[str | None] = mapped_column(String(255))
    category: Mapped[QuestionCategory | None] = mapped_column(
        Enum(QuestionCategory, name="question_category")
    )
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversation.id"))
    asked_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.UTC),
        server_default=func.now(),
    )

    conversation: Mapped[Conversation] = relationship(back_populates="questions")
    answer: Mapped[Answer | None] = relationship(back_populates="question")

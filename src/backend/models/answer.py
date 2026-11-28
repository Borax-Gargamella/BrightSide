"""Answer of the assistant (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.associations import answer_content

if TYPE_CHECKING:
    from models.knowledge_base_content import KnowledgeBaseContent
    from models.question import Question


class Answer(db.Model):
    """Answer to one question, with the knowledge base contents it cites."""

    __tablename__ = "answer"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    cited_sources: Mapped[str | None] = mapped_column(Text)
    suggested_section: Mapped[str | None] = mapped_column(String(255))
    question_id: Mapped[int] = mapped_column(ForeignKey("question.id"), unique=True)

    question: Mapped[Question] = relationship(back_populates="answer")
    contents: Mapped[list[KnowledgeBaseContent]] = relationship(secondary=answer_content)

"""Content of the assistant's knowledge base (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.types import FullTextVector, VectorEmbedding

if TYPE_CHECKING:
    from models.kb_node import KbNode
    from models.kb_section import KbSection


class KnowledgeBaseContent(db.Model):
    """One chunk of the knowledge base, the row the search looks at and an answer cites.

    `title` is the title of the document, `topic` the path of its headings, `text` the text of
    the chunk, `embedding` the vector of the text to index. The `structured` profile holds one
    chunk per section of a document, with its summary; the `b0` baseline profile holds plain
    windows of the document and has no section. The rows are rewritten at each build.
    """

    __tablename__ = "knowledge_base_content"
    __table_args__ = (
        CheckConstraint(
            "index_profile IN ('structured', 'b0')", name="knowledge_base_content_index_profile"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    topic: Mapped[str] = mapped_column(String(255))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(VectorEmbedding)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kb_node.id", ondelete="CASCADE"), index=True
    )
    section_id: Mapped[int | None] = mapped_column(ForeignKey("kb_section.id", ondelete="CASCADE"))
    index_profile: Mapped[str] = mapped_column(String(16), default="structured")
    position: Mapped[int | None] = mapped_column(Integer)
    embed_text: Mapped[str | None] = mapped_column(Text)
    token_count: Mapped[int | None] = mapped_column(Integer)
    span_start: Mapped[int | None] = mapped_column(Integer)
    span_end: Mapped[int | None] = mapped_column(Integer)
    lex: Mapped[str | None] = mapped_column(FullTextVector)
    summary: Mapped[str | None] = mapped_column(Text)
    summary_embedding: Mapped[list[float] | None] = mapped_column(VectorEmbedding)
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)

    document: Mapped[KbNode | None] = relationship(back_populates="contents")
    section: Mapped[KbSection | None] = relationship(back_populates="contents")

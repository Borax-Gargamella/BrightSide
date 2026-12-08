"""Section of a knowledge base document (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import JSON, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db

if TYPE_CHECKING:
    from models.kb_node import KbNode
    from models.knowledge_base_content import KnowledgeBaseContent


class KbSection(db.Model):
    """Heading of a document with its blocks, up to the next heading of the same level.

    Level 0 is the preamble, before the first heading; `heading_path` lists the headings from
    level 1 down to this section. The whole table is rewritten at each build.
    """

    __tablename__ = "kb_section"
    __table_args__ = (UniqueConstraint("document_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kb_node.id", ondelete="CASCADE"), index=True
    )
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("kb_section.id", ondelete="CASCADE"))
    level: Mapped[int] = mapped_column(Integer)
    heading: Mapped[str] = mapped_column(Text)
    heading_path: Mapped[list[str]] = mapped_column(JSON)
    position: Mapped[int] = mapped_column(Integer)
    span_start: Mapped[int] = mapped_column(Integer)
    span_end: Mapped[int] = mapped_column(Integer)
    token_count: Mapped[int] = mapped_column(Integer)

    document: Mapped[KbNode] = relationship(back_populates="sections")
    parent: Mapped[KbSection | None] = relationship(
        remote_side="KbSection.id", back_populates="children"
    )
    children: Mapped[list[KbSection]] = relationship(back_populates="parent")
    contents: Mapped[list[KnowledgeBaseContent]] = relationship(
        back_populates="section", cascade="all, delete-orphan"
    )

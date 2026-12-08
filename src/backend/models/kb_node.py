"""Node of the knowledge base tree (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import JSON, CheckConstraint, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from extensions import db
from models.types import VectorEmbedding

if TYPE_CHECKING:
    from models.kb_section import KbSection
    from models.knowledge_base_content import KnowledgeBaseContent


class KbNode(db.Model):
    """One node of the knowledge base tree, root, set or document, copied from the manifest.

    The whole table is rewritten at each build: no version and no soft delete.
    """

    __tablename__ = "kb_node"
    __table_args__ = (
        CheckConstraint("kind IN ('root', 'set', 'document')", name="kb_node_kind"),
        CheckConstraint(
            "description_origin IN ('manual', 'generated', 'approved')",
            name="kb_node_description_origin",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    path: Mapped[str] = mapped_column(String(255), unique=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kb_node.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    description_origin: Mapped[str] = mapped_column(String(16))
    description_embedding: Mapped[list[float] | None] = mapped_column(VectorEmbedding)
    node_metadata: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    file: Mapped[str | None] = mapped_column(String(255))

    parent: Mapped[KbNode | None] = relationship(remote_side="KbNode.id", back_populates="children")
    children: Mapped[list[KbNode]] = relationship(order_by="KbNode.path", back_populates="parent")
    sections: Mapped[list[KbSection]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )
    contents: Mapped[list[KnowledgeBaseContent]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )

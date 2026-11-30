"""Content of the assistant's knowledge base (`docs/conventions.md` section 2.2)."""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db
from models.types import VectorEmbedding


class KnowledgeBaseContent(db.Model):
    """Text the assistant may cite, with its embedding for the similarity search."""

    __tablename__ = "knowledge_base_content"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    topic: Mapped[str] = mapped_column(String(255))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(VectorEmbedding)

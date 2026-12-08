"""One build of the knowledge base index (`docs/conventions.md` section 2.2)."""

from __future__ import annotations

import datetime

from sqlalchemy import JSON, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db


class IndexBuild(db.Model):
    """One run of the index build, with the model it used and the counts it wrote.

    One row per build, kept when the tables of the index are rewritten.
    """

    __tablename__ = "index_build"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    embedding_model: Mapped[str] = mapped_column(String(255))
    embedding_dim: Mapped[int] = mapped_column(Integer)
    counts: Mapped[dict] = mapped_column(JSON, default=dict)

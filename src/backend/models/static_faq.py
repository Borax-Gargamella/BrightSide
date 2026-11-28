"""Static FAQ (`docs/conventions.md` section 2.2)."""

from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db


class StaticFaq(db.Model):
    """Question and answer shown when the LLM is unavailable (`RNF_AF_7`)."""

    __tablename__ = "static_faq"

    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)

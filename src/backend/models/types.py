"""Column types shared by the models."""

from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator, TypeEngine

EMBEDDING_DIMENSIONS = 768


class VectorEmbedding(TypeDecorator):
    """Embedding of a knowledge base content.

    It is a pgvector `vector(768)` on PostgreSQL and a JSON list elsewhere, so that the
    tests can run on SQLite. Values are read back as lists of floats on every database.
    """

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        """Choose the column type for the database in use.

        Args:
            dialect: The SQLAlchemy dialect of the connection.

        Returns:
            `Vector(768)` on PostgreSQL, `JSON` on any other database.
        """
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(EMBEDDING_DIMENSIONS))
        return dialect.type_descriptor(JSON())

    def process_result_value(self, value: Any, dialect: Dialect) -> list[float] | None:
        """Return the stored embedding as a list of floats.

        Args:
            value: The value read from the database (a numpy array on PostgreSQL).
            dialect: The SQLAlchemy dialect of the connection.

        Returns:
            The embedding as a list of floats, or None when it is not set.
        """
        if value is None:
            return None
        return [float(component) for component in value]

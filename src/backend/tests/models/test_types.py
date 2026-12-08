from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Text
from sqlalchemy.dialects import postgresql, sqlite

from models.types import EMBEDDING_DIMENSIONS, FullTextVector, VectorEmbedding


def test_vector_embedding_is_a_pgvector_column_on_postgresql():
    column_type = VectorEmbedding().load_dialect_impl(postgresql.dialect())

    assert isinstance(column_type, Vector)
    assert column_type.dim == EMBEDDING_DIMENSIONS == 768


def test_vector_embedding_is_json_on_sqlite():
    column_type = VectorEmbedding().load_dialect_impl(sqlite.dialect())

    assert isinstance(column_type, JSON)


def test_vector_embedding_is_read_back_as_a_list_of_floats():
    embedding = VectorEmbedding()

    assert embedding.process_result_value((1, 2.5), postgresql.dialect()) == [1.0, 2.5]
    assert embedding.process_result_value(None, postgresql.dialect()) is None


def test_full_text_vector_is_text_on_sqlite():
    column_type = FullTextVector().load_dialect_impl(sqlite.dialect())

    assert isinstance(column_type, Text)


def test_full_text_vector_is_tsvector_on_postgresql():
    column_type = FullTextVector().load_dialect_impl(postgresql.dialect())

    assert isinstance(column_type, postgresql.TSVECTOR)

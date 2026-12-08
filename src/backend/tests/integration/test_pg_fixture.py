"""The PostgreSQL fixture works: pgvector, the Italian dictionary, every table of the models."""

from flask import current_app
from sqlalchemy import inspect, text

from extensions import db


def test_pg_database_has_vector_and_italian_config(pg_database):
    row = pg_database.session.execute(
        text("select extversion from pg_extension where extname = 'vector'")
    ).fetchone()
    assert row is not None, "the vector extension is not installed"
    assert row[0], "the vector extension reports no version"

    tsvector = pg_database.session.execute(
        text("select to_tsvector('italian', 'detrazioni fotovoltaiche')")
    ).fetchone()[0]
    assert "detrazion" in tsvector


def test_pg_database_creates_every_table(pg_database):
    tables = set(inspect(pg_database.engine).get_table_names())
    assert {
        "kb_node",
        "kb_section",
        "index_build",
        "knowledge_base_content",
    } <= tables


def test_pg_app_starts_from_an_empty_schema(pg_app):
    # `current_app` and `db.engine` only answer inside an application context, the one the
    # fixture yields in, and the schema the fixture leaves behind is the empty one.
    assert current_app.config["TESTING"] is True
    assert current_app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql+psycopg2://")
    assert inspect(db.engine).get_table_names() == []

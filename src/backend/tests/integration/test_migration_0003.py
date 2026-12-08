"""Migration 0003 on PostgreSQL: the tables of the index, the new columns, the GIN index.

These tests run only under `pytest -m postgres`: the `pg_app` fixture of `conftest.py` skips
without `TEST_DATABASE_URL` and empties the schema before every test, so each test runs
its own `upgrade` from an empty schema, exactly like a fresh database would.
"""

from collections.abc import Iterator

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect, text

from extensions import db

HEAD = "0003"
BEFORE = "0002"
CONTENT = "knowledge_base_content"
INDEX_TABLES = ("index_build", "kb_node", "kb_section")
# What `0002` had already put on `knowledge_base_content`, and what `0003` adds on top.
OLD_COLUMNS = ("id", "title", "topic", "text", "embedding")
NEW_COLUMNS = (
    "document_id",
    "section_id",
    "index_profile",
    "position",
    "embed_text",
    "token_count",
    "span_start",
    "span_end",
    "lex",
    "summary",
    "summary_embedding",
    "content_hash",
)
# The one object the database has and the models have not: the models declare the `lex`
# column only, the GIN index lives in the migration, so Alembic sees it as an extra.
EXPECTED_DIFFS = {(CONTENT, "remove_index", "ix_knowledge_base_content_lex")}


def _upgrade(revision: str = HEAD) -> None:
    """Run the migrations up to `revision` on the database of the application.

    Args:
        revision: The revision to reach, the head of the branch by default.
    """
    upgrade(revision=revision)


@pytest.fixture
def at_head(pg_app) -> Iterator:
    """The empty schema of `pg_app`, migrated up to `0003`.

    Args:
        pg_app: The application on the throw-away PostgreSQL, its schema empty.

    Yields:
        The application, inside its application context, with the schema at `0003`.
    """
    _upgrade()
    yield pg_app


def _tables() -> set[str]:
    """The names of the tables the database has now.

    Returns:
        The names of the tables of the `public` schema.
    """
    return set(inspect(db.engine).get_table_names())


def _columns(table: str) -> set[str]:
    """The names of the columns of a table, read from the database.

    Args:
        table: The table to look at.

    Returns:
        The names of its columns.
    """
    return {column["name"] for column in inspect(db.engine).get_columns(table)}


def _column_type(table: str, column: str) -> str:
    """The type of a column as PostgreSQL sees it.

    Args:
        table: The table the column belongs to.
        column: The name of the column.

    Returns:
        The type as `format_type` renders it, for instance `vector(768)`.
    """
    row = db.session.execute(
        text(
            "select format_type(atttypid, atttypmod) from pg_attribute "
            "where attrelid = cast(:table as regclass) and attname = :column"
        ),
        {"table": table, "column": column},
    ).fetchone()
    assert row is not None, f"{table}.{column} is not in the schema"
    return row[0]


def _index_definitions(table: str) -> dict[str, str]:
    """The indexes PostgreSQL has on a table, by name.

    Args:
        table: The table to look at.

    Returns:
        The `CREATE INDEX` statement of every index, by index name.
    """
    rows = db.session.execute(
        text("select indexname, indexdef from pg_indexes where tablename = :table"),
        {"table": table},
    ).fetchall()
    return {row[0]: row[1] for row in rows}


def _name(diff: tuple) -> str:
    """The name of the object a single Alembic diff is about: an index, a column, a table.

    Args:
        diff: One difference reported by `compare_metadata`.

    Returns:
        Its name, or a question mark when Alembic gives no name at all.
    """
    for part in reversed(diff[1:]):
        name = getattr(part, "name", None)
        if name:
            return str(name)
        if isinstance(part, str):
            return part
    return "?"


def _table(diff: tuple) -> str:
    """The table a single Alembic diff belongs to, the table itself when it is a whole table.

    Args:
        diff: One difference reported by `compare_metadata`.

    Returns:
        The name of the table it belongs to, or a question mark when it has none.
    """
    if diff[0] in ("add_table", "remove_table"):
        return _name(diff)
    table = getattr(diff[-1], "table", None)
    if table is not None:
        return str(table.name)
    for part in diff[1:]:
        if isinstance(part, str):
            return part
    return "?"


def _flat(diff: tuple) -> set[tuple[str, str, str]]:
    """One `(table, kind, name)` tuple for a difference of `compare_metadata`, and for each
    difference it groups under a single table.

    Args:
        diff: One difference reported by `compare_metadata`, or a group of them.

    Returns:
        One `(table, kind, name)` tuple for every difference it holds.
    """
    if diff[0] == "modify_table":
        return {(_name(diff), sub[0], _name(sub)) for sub in diff[2]}
    if isinstance(diff[0], tuple):
        return {found for sub in diff for found in _flat(sub)}
    return {(_table(diff), diff[0], _name(diff))}


def _diffs() -> set[tuple[str, str, str]]:
    """Every difference Alembic sees between the migrated database and the models.

    Returns:
        One `(table, kind, name)` tuple per difference, as `compare_metadata` reports them.
    """
    with db.engine.connect() as connection:
        context = MigrationContext.configure(connection)
        return {found for diff in compare_metadata(context, db.metadata) for found in _flat(diff)}


def test_migration_0003_upgrade_downgrade(pg_app):
    """`0003` creates the three tables and the new columns, `downgrade` gives them back."""
    _upgrade()
    assert set(INDEX_TABLES) <= _tables()
    assert set(NEW_COLUMNS) <= _columns(CONTENT)

    downgrade(revision=BEFORE)
    assert not set(INDEX_TABLES) & _tables()
    assert _columns(CONTENT) == set(OLD_COLUMNS)

    _upgrade()
    assert set(INDEX_TABLES) <= _tables()
    assert set(NEW_COLUMNS) <= _columns(CONTENT)


def test_lex_column_is_tsvector(at_head):
    """The lexical channel is a real `tsvector`, the column the search matches on."""
    assert _column_type(CONTENT, "lex") == "tsvector"


def test_gin_index_exists(at_head):
    """The GIN index on `lex` is there, and it is a GIN index."""
    definitions = _index_definitions(CONTENT)
    assert "ix_knowledge_base_content_lex" in definitions
    assert "using gin" in definitions["ix_knowledge_base_content_lex"].lower()


def test_migration_matches_the_models(at_head):
    """Migrated to the head, the database and the models of the index are the same thing.

    Only the four tables of the index are compared: the tables of `0001` and `0002` may
    show their own differences, and those are printed and left alone. The GIN index is the
    one expected difference, the models do not declare it.
    """
    tables = INDEX_TABLES + (CONTENT,)
    found = _diffs()
    mine = sorted(diff for diff in found if diff[0] in tables)
    others = sorted(diff for diff in found if diff[0] not in tables)
    print(f"\ndifferences on the other tables: {others or 'none'}")
    assert mine == sorted(EXPECTED_DIFFS)


def test_vectors_have_768_dimensions(at_head):
    """Both embedding columns are `vector(768)`, the dimension of the model in use."""
    assert _column_type("kb_node", "description_embedding") == "vector(768)"
    assert _column_type(CONTENT, "summary_embedding") == "vector(768)"
    assert _column_type(CONTENT, "embedding") == "vector(768)"

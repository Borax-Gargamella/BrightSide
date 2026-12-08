"""Migration 0004 on PostgreSQL: the state of a conversation and the timestamp of a question.

These tests run only under `pytest -m postgres`: the `pg_app` fixture of `conftest.py` skips
without `TEST_DATABASE_URL` and empties the schema before every test, so each test runs
its own `upgrade` from an empty schema, exactly like a fresh database would.
"""

from collections.abc import Iterator

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect

from extensions import db

HEAD = "0004"
BEFORE = "0003"
CONVERSATION = "conversation"
QUESTION = "question"
# What `0004` puts on the two tables it touches, and what `0003` had left them with.
NEW_COLUMNS = {
    CONVERSATION: (
        "owner_key",
        "warnings",
        "blocked_until",
        "rate_window_start",
        "rate_count",
    ),
    QUESTION: ("asked_at",),
}
OLD_COLUMNS = {
    CONVERSATION: {"id", "screen", "source_field", "started_at"},
    QUESTION: {"id", "text", "validation_result", "category", "conversation_id"},
}
OWNER_KEY_CONSTRAINT = "uq_conversation_owner_key"
# The models declare `owner_key` unique without a name of its own, so Alembic matches it by
# columns: nothing here should be left to say about the two tables the migration touches.
EXPECTED_DIFFS: set[tuple[str, str, str]] = set()


def _upgrade(revision: str = HEAD) -> None:
    """Run the migrations up to `revision` on the database of the application.

    Args:
        revision: The revision to reach, the head of the branch by default.
    """
    upgrade(revision=revision)


@pytest.fixture
def at_head(pg_app) -> Iterator:
    """The empty schema of `pg_app`, migrated up to `0004`.

    Args:
        pg_app: The application on the throw-away PostgreSQL, its schema empty.

    Yields:
        The application, inside its application context, with the schema at `0004`.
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


def _unique_constraints(table: str) -> dict[str, list[str]]:
    """The unique constraints PostgreSQL has on a table, by name.

    Args:
        table: The table to look at.

    Returns:
        The columns of every unique constraint, by constraint name.
    """
    return {
        constraint["name"]: constraint["column_names"]
        for constraint in inspect(db.engine).get_unique_constraints(table)
    }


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


def test_migration_0004_upgrade_downgrade(pg_app):
    """`0004` adds the state columns and the unique key, `downgrade` gives them back."""
    _upgrade()
    for table, columns in NEW_COLUMNS.items():
        assert set(columns) <= _columns(table)
    assert OWNER_KEY_CONSTRAINT in _unique_constraints(CONVERSATION)

    downgrade(revision=BEFORE)
    assert _tables() >= {CONVERSATION, QUESTION}
    for table, columns in OLD_COLUMNS.items():
        assert _columns(table) == columns
    assert OWNER_KEY_CONSTRAINT not in _unique_constraints(CONVERSATION)

    _upgrade()
    for table, columns in NEW_COLUMNS.items():
        assert set(columns) <= _columns(table)
    assert OWNER_KEY_CONSTRAINT in _unique_constraints(CONVERSATION)


def test_owner_key_unique_constraint_exists(at_head):
    """The owner key has its unique constraint, and it covers the one column of the owner."""
    constraints = _unique_constraints(CONVERSATION)
    assert OWNER_KEY_CONSTRAINT in constraints
    assert constraints[OWNER_KEY_CONSTRAINT] == ["owner_key"]


def test_migration_matches_the_models(at_head):
    """Migrated to the head, the database and the models are the same thing.

    Only the two tables `0004` touches are compared: the other tables may show their own
    differences, and those are printed and left alone.
    """
    tables = (CONVERSATION, QUESTION)
    found = _diffs()
    mine = sorted(diff for diff in found if diff[0] in tables)
    others = sorted(diff for diff in found if diff[0] not in tables)
    print(f"\ndifferences on the other tables: {others or 'none'}")
    assert mine == sorted(EXPECTED_DIFFS)

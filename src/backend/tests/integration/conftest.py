"""Fixtures of the integration tests, the ones that need a real PostgreSQL.

Run with `TEST_DATABASE_URL` pointing at a throw-away PostgreSQL with pgvector and
`pytest -m postgres`. Without that variable
every test of this folder skips, so the normal SQLite suite is not affected.

The marker is added here, by `pytest_collection_modifyitems`, and not with a `pytestmark` in
each module: a new file of this folder is picked up by `pytest -m postgres` without having to
remember the marker, and the test modules stay free of the plumbing.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

from app import create_app
from config import TestConfig, _database_url
from extensions import db

INTEGRATION_DIR = Path(__file__).resolve().parent

# The schema is emptied before every test, so a migration test starts from nothing.
RESET_SQL = (
    "DROP SCHEMA public CASCADE",
    "CREATE SCHEMA public",
    "CREATE EXTENSION IF NOT EXISTS vector",
)


def pytest_collection_modifyitems(items):
    """Mark every test of this folder `postgres`: only `pytest -m postgres` should run them.

    Args:
        items: Every item collected in the session, the tests of the other folders too.
    """
    for item in items:
        if INTEGRATION_DIR in item.path.resolve().parents:
            item.add_marker(pytest.mark.postgres)


def _pg_config(pg_url: str) -> type[TestConfig]:
    """`TestConfig` pointed at the throw-away PostgreSQL instead of in-memory SQLite.

    Args:
        pg_url: The URL of the test database, with the psycopg2 driver.

    Returns:
        A configuration class to give to `create_app`.
    """
    return type(
        "PostgresTestConfig",
        (TestConfig,),
        {"SQLALCHEMY_DATABASE_URI": pg_url, "TESTING": True},
    )


def _reset_schema() -> None:
    """Empty the `public` schema and put the `vector` extension back with it."""
    with db.engine.begin() as connection:
        for statement in RESET_SQL:
            connection.execute(text(statement))


@pytest.fixture(scope="session")
def pg_url() -> str:
    """The URL of the throw-away database, normalised the way `config` normalises it.

    Returns:
        The URL with the psycopg2 driver; the test skips when `TEST_DATABASE_URL` is missing.
    """
    url = _database_url(os.environ.get("TEST_DATABASE_URL"))
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    return url


@pytest.fixture
def pg_app(pg_url: str) -> Iterator[Flask]:
    """An application on the test database, yielded inside an application context.

    The schema is empty when the test starts, so a migration test sees what it creates.

    Args:
        pg_url: The URL of the throw-away database.

    Yields:
        The configured application, inside its own application context.
    """
    app = create_app(_pg_config(pg_url))
    with app.app_context():
        _reset_schema()
        yield app
        db.engine.dispose()


@pytest.fixture
def pg_database(pg_app) -> Iterator[SQLAlchemy]:
    """The test database with every table of the models, inside an application context.

    Args:
        pg_app: The application on the throw-away database, its schema empty.

    Yields:
        The `db` extension, ready to use.
    """
    db.create_all()
    yield db
    db.session.remove()
    db.drop_all()
    db.engine.dispose()

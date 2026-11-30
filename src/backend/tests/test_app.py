import pytest
from flask import Flask

from app import create_app
from config import TestConfig, _database_url
from extensions import db


def test_create_app_with_test_config_uses_in_memory_database():
    app = create_app(TestConfig)

    assert isinstance(app, Flask)
    assert app.testing is True
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"
    with app.app_context():
        assert db.engine.url.drivername == "sqlite"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "postgresql://user:pw@host/db?sslmode=require",
            "postgresql+psycopg2://user:pw@host/db?sslmode=require",
        ),
        ("postgres://user:pw@host/db", "postgresql+psycopg2://user:pw@host/db"),
        ("postgresql+psycopg2://user:pw@host/db", "postgresql+psycopg2://user:pw@host/db"),
        ("sqlite:///dev.db", "sqlite:///dev.db"),
        (None, None),
    ],
)
def test_database_url_uses_the_psycopg2_driver_for_postgresql(raw, expected):
    assert _database_url(raw) == expected

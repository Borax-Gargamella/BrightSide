from flask import Flask

from app import create_app
from config import TestConfig
from extensions import db


def test_create_app_with_test_config_uses_in_memory_database():
    app = create_app(TestConfig)

    assert isinstance(app, Flask)
    assert app.testing is True
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"
    with app.app_context():
        assert db.engine.url.drivername == "sqlite"

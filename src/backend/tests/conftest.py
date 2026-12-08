import pytest

from app import create_app
from config import TestConfig
from extensions import db


def pytest_configure(config):
    """Register the markers of the tests, so `-m` can select them without warnings.

    Args:
        config: The pytest configuration.
    """
    config.addinivalue_line(
        "markers", "postgres: integration test on a real PostgreSQL (TEST_DATABASE_URL)"
    )


@pytest.fixture
def app():
    return create_app(TestConfig)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def database(app):
    """Empty SQLite database with every table, inside an application context."""
    with app.app_context():
        db.create_all()
        yield db
        db.session.remove()
        db.drop_all()
        db.engine.dispose()

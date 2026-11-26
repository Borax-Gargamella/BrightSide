"""Application configuration, read from environment variables (see `.env.example`)."""

import os


def _parse_origins(value: str | None) -> list[str] | str:
    """Turn the comma-separated `CORS_ORIGINS` value into a list of origins.

    Args:
        value: The raw value of the variable, or None when it is not set.

    Returns:
        The list of origins, or "*" (every origin) when the variable is empty or not set.
    """
    if not value or value.strip() == "*":
        return "*"
    return [origin.strip() for origin in value.split(",") if origin.strip()]


class Config:
    """Configuration used when the backend runs for real (development or production)."""

    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    CORS_ORIGINS = _parse_origins(os.environ.get("CORS_ORIGINS"))
    TESTING = False


class TestConfig(Config):
    """Configuration for the tests: an in-memory SQLite database, no real services."""

    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    CORS_ORIGINS = "*"
    TESTING = True

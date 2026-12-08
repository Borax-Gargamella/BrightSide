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


def _database_url(value: str | None) -> str | None:
    """Make a PostgreSQL URL use the psycopg2 driver, the one in `requirements.txt`.

    SQLAlchemy 2.1 picks psycopg 3 for `postgresql://` URLs, and Neon gives URLs in that
    form (or `postgres://`). Other URLs, such as SQLite, are returned unchanged.

    Args:
        value: The raw value of `DATABASE_URL`, or None when it is not set.

    Returns:
        The URL to give to SQLAlchemy, or None when the variable is not set.
    """
    if not value:
        return value
    for prefix in ("postgresql://", "postgres://"):
        if value.startswith(prefix):
            return "postgresql+psycopg2://" + value[len(prefix) :]
    return value


def _parse_bool(value: str | None) -> bool:
    """Read a boolean environment variable: only 1, true, yes and on are true.

    Args:
        value: The raw value of the variable, or None when it is not set.

    Returns:
        True when the trimmed value, lowercased, is one of the words above; False otherwise.
    """
    return value is not None and value.strip().lower() in ("1", "true", "yes", "on")


def _str_setting(name: str) -> str | None:
    """Read a string environment variable, where an empty value counts as not set.

    Args:
        name: The name of the variable.

    Returns:
        The value without the surrounding spaces, or None when it is empty or not set.
    """
    value = os.environ.get(name)
    if value is None:
        return None
    return value.strip() or None


def _int_setting(name: str, default: int) -> int:
    """Read an integer environment variable, keeping the default when it cannot be read.

    Args:
        name: The name of the variable.
        default: The value to keep when the variable is empty, unset or not a number.

    Returns:
        The number written in the variable, or `default`.
    """
    value = _str_setting(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _float_setting(name: str, default: float) -> float:
    """Read a decimal environment variable, keeping the default when it cannot be read.

    Args:
        name: The name of the variable.
        default: The value to keep when the variable is empty, unset or not a number.

    Returns:
        The number written in the variable, or `default`.
    """
    value = _str_setting(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


class Config:
    """Configuration used when the backend runs for real (development or production)."""

    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _database_url(os.environ.get("DATABASE_URL"))
    TEST_DATABASE_URL = _database_url(os.environ.get("TEST_DATABASE_URL"))
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    CORS_ORIGINS = _parse_origins(os.environ.get("CORS_ORIGINS"))
    TESTING = False

    # Assistant (UC_AI_1). The names are listed in `.env.example`, the values stay in `.env`;
    # an empty variable counts as not set and the defaults below apply.
    LLM_API_KEY = _str_setting("LLM_API_KEY")
    LLM_BASE_URL = _str_setting("LLM_BASE_URL")
    LLM_MODEL = _str_setting("LLM_MODEL")
    LLM_SUPPORTS_IMAGES = _parse_bool(os.environ.get("LLM_SUPPORTS_IMAGES"))
    # The validator answers with its own model, or with the main one when it has no own model.
    VALIDATOR_MODEL = _str_setting("VALIDATOR_MODEL") or _str_setting("LLM_MODEL")
    EMBEDDING_MODEL = _str_setting("EMBEDDING_MODEL")
    EMBEDDING_DIM = _int_setting("EMBEDDING_DIM", 768)
    # Ask the provider for vectors of `EMBEDDING_DIM` (`dimensions` of the OpenAI API): needed by
    # the models whose native size is larger, such as OpenAI text-embedding-3 (1536).
    EMBEDDING_SEND_DIMENSIONS = _parse_bool(os.environ.get("EMBEDDING_SEND_DIMENSIONS"))
    # The endpoint of the embeddings, the LLM one above when this one is empty.
    EMBEDDING_BASE_URL = _str_setting("EMBEDDING_BASE_URL") or _str_setting("LLM_BASE_URL")
    # Prefixes the embedding model wants before a query and before a document; the trailing
    # space is part of them, so they are read as they are. Empty: the text goes alone.
    EMBEDDING_QUERY_PREFIX = os.environ.get("EMBEDDING_QUERY_PREFIX") or ""
    EMBEDDING_DOCUMENT_PREFIX = os.environ.get("EMBEDDING_DOCUMENT_PREFIX") or ""
    # The reranker is optional and a local llama.cpp server has no key.
    RERANKER_BASE_URL = _str_setting("RERANKER_BASE_URL")
    RERANKER_API_KEY = _str_setting("RERANKER_API_KEY")
    RERANKER_MODEL = _str_setting("RERANKER_MODEL")
    # The relevance threshold is calibrated on the evaluation set: until then every hit passes.
    ASSISTANT_RELEVANCE_THRESHOLD = _float_setting("ASSISTANT_RELEVANCE_THRESHOLD", 0.0)
    ASSISTANT_BLOCK_MINUTES = _int_setting("ASSISTANT_BLOCK_MINUTES", 10)
    ASSISTANT_MAX_EXCHANGES = _int_setting("ASSISTANT_MAX_EXCHANGES", 50)
    ASSISTANT_RATE_LIMIT_PER_HOUR = _int_setting("ASSISTANT_RATE_LIMIT_PER_HOUR", 30)
    # How long one question may take, in seconds, before the models are given up on.
    ASSISTANT_TIMEOUT_SECONDS = _float_setting("ASSISTANT_TIMEOUT_SECONDS", 10.0)
    # How many pieces of evidence the second control of the assistant is shown.
    ASSISTANT_V2_EVIDENCE = _int_setting("ASSISTANT_V2_EVIDENCE", 5)
    # How many pieces of evidence the answer is built on, the best ones.
    ASSISTANT_ANSWER_EVIDENCE = _int_setting("ASSISTANT_ANSWER_EVIDENCE", 15)
    # Where the original documents of the knowledge base are kept: a path of this machine only.
    KB_SOURCE_DIR = _str_setting("KB_SOURCE_DIR")
    # The folder of the original documents added after the first copy, same layout (`fonti/`,
    # `ingestion/`): a path of this machine only, like the one above.
    KB_ADDED_SOURCE_DIR = _str_setting("KB_ADDED_SOURCE_DIR")


class TestConfig(Config):
    """Configuration for the tests: an in-memory SQLite database, no real services."""

    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    CORS_ORIGINS = "*"
    TESTING = True
    # No key of a real provider reaches the tests from the `.env` of the developer's machine.
    LLM_API_KEY = None
    RERANKER_API_KEY = None

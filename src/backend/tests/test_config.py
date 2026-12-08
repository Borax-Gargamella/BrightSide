"""Tests for the assistant settings read from the environment (see `.env.example`)."""

import importlib
import os

import pytest

import config

# The assistant variables listed in `.env.example`: every test sets the ones it needs and the
# autouse fixture puts the environment back as it was before the test session started.
ASSISTANT_VARIABLES = (
    "LLM_API_KEY",
    "LLM_BASE_URL",
    "LLM_MODEL",
    "LLM_SUPPORTS_IMAGES",
    "VALIDATOR_MODEL",
    "EMBEDDING_MODEL",
    "EMBEDDING_DIM",
    "EMBEDDING_BASE_URL",
    "EMBEDDING_QUERY_PREFIX",
    "EMBEDDING_DOCUMENT_PREFIX",
    "RERANKER_BASE_URL",
    "RERANKER_API_KEY",
    "RERANKER_MODEL",
    "ASSISTANT_RELEVANCE_THRESHOLD",
    "ASSISTANT_BLOCK_MINUTES",
    "ASSISTANT_MAX_EXCHANGES",
    "ASSISTANT_RATE_LIMIT_PER_HOUR",
    "KB_SOURCE_DIR",
    "KB_ADDED_SOURCE_DIR",
    "TEST_DATABASE_URL",
)

# The defaults of the assistant settings, what `Config` keeps when a variable
# is empty or not set. `_database_url` passes an empty URL through unchanged: no database.
DEFAULTS = {
    "LLM_API_KEY": None,
    "LLM_BASE_URL": None,
    "LLM_MODEL": None,
    "LLM_SUPPORTS_IMAGES": False,
    "VALIDATOR_MODEL": None,
    "EMBEDDING_MODEL": None,
    "EMBEDDING_DIM": 768,
    "EMBEDDING_BASE_URL": None,
    "EMBEDDING_QUERY_PREFIX": "",
    "EMBEDDING_DOCUMENT_PREFIX": "",
    "RERANKER_BASE_URL": None,
    "RERANKER_API_KEY": None,
    "RERANKER_MODEL": None,
    "ASSISTANT_RELEVANCE_THRESHOLD": 0.0,
    "ASSISTANT_BLOCK_MINUTES": 10,
    "ASSISTANT_MAX_EXCHANGES": 50,
    "ASSISTANT_RATE_LIMIT_PER_HOUR": 30,
    "KB_SOURCE_DIR": None,
    "KB_ADDED_SOURCE_DIR": None,
    "TEST_DATABASE_URL": "",
}


@pytest.fixture(autouse=True)
def original_environment():
    """Leave `config` as it was found, reloaded with the environment of the test session.

    Yields:
        Nothing: the fixture only restores the environment and reloads the module.
    """
    saved = dict(os.environ)
    yield
    os.environ.clear()
    os.environ.update(saved)
    importlib.reload(config)


def reload_config(monkeypatch, **values):
    """Reload `config` with the given assistant variables in the environment.

    Args:
        monkeypatch: The pytest monkeypatch, which removes the variables again.
        **values: The variables to set, one per name; None leaves the variable unset.
            Every other assistant variable is removed, so the machine cannot leak into the test.

    Returns:
        The reloaded `config` module.
    """
    for name in ASSISTANT_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    for name, value in values.items():
        if value is not None:
            monkeypatch.setenv(name, value)
    return importlib.reload(config)


def test_config_reads_assistant_variables(monkeypatch):
    settings = reload_config(
        monkeypatch,
        LLM_API_KEY="test-llm-key",
        LLM_BASE_URL="https://api.example.com/v1",
        LLM_MODEL="test-llm-model",
        LLM_SUPPORTS_IMAGES="true",
        VALIDATOR_MODEL="test-validator-model",
        EMBEDDING_MODEL="test-embedding-model",
        EMBEDDING_DIM="1024",
        RERANKER_BASE_URL="http://127.0.0.1:8081/v1",
        RERANKER_API_KEY="test-reranker-key",
        RERANKER_MODEL="test-reranker-model",
        ASSISTANT_RELEVANCE_THRESHOLD="0.35",
        ASSISTANT_BLOCK_MINUTES="15",
        ASSISTANT_MAX_EXCHANGES="60",
        ASSISTANT_RATE_LIMIT_PER_HOUR="12",
        KB_SOURCE_DIR="C:/knowledge_base_sources",
        KB_ADDED_SOURCE_DIR="C:/knowledge_base_added_sources",
        TEST_DATABASE_URL="postgresql://user:pw@host/testdb",
    ).Config

    assert settings.LLM_API_KEY == "test-llm-key"
    assert settings.LLM_BASE_URL == "https://api.example.com/v1"
    assert settings.LLM_MODEL == "test-llm-model"
    assert settings.LLM_SUPPORTS_IMAGES is True
    assert settings.VALIDATOR_MODEL == "test-validator-model"
    assert settings.EMBEDDING_MODEL == "test-embedding-model"
    assert settings.EMBEDDING_DIM == 1024
    assert settings.RERANKER_BASE_URL == "http://127.0.0.1:8081/v1"
    assert settings.RERANKER_API_KEY == "test-reranker-key"
    assert settings.RERANKER_MODEL == "test-reranker-model"
    assert pytest.approx(settings.ASSISTANT_RELEVANCE_THRESHOLD) == 0.35
    assert settings.ASSISTANT_BLOCK_MINUTES == 15
    assert settings.ASSISTANT_MAX_EXCHANGES == 60
    assert settings.ASSISTANT_RATE_LIMIT_PER_HOUR == 12
    assert settings.KB_SOURCE_DIR == "C:/knowledge_base_sources"
    assert settings.KB_ADDED_SOURCE_DIR == "C:/knowledge_base_added_sources"
    assert settings.TEST_DATABASE_URL == "postgresql+psycopg2://user:pw@host/testdb"


def test_config_assistant_limits_defaults(monkeypatch):
    settings = reload_config(monkeypatch).Config

    assert settings.ASSISTANT_BLOCK_MINUTES == 10
    assert settings.ASSISTANT_MAX_EXCHANGES == 50
    assert settings.ASSISTANT_RATE_LIMIT_PER_HOUR == 30
    assert settings.EMBEDDING_DIM == 768
    assert pytest.approx(settings.ASSISTANT_RELEVANCE_THRESHOLD) == 0.0

    # An empty value counts as unset for every variable, and a number that is not a number
    # keeps its default.
    empty = reload_config(monkeypatch, **{name: "" for name in ASSISTANT_VARIABLES}).Config
    for name, expected in DEFAULTS.items():
        assert getattr(empty, name) == expected

    broken = reload_config(
        monkeypatch,
        EMBEDDING_DIM="many",
        ASSISTANT_BLOCK_MINUTES="ten",
        ASSISTANT_RELEVANCE_THRESHOLD="alto",
    ).Config
    assert broken.EMBEDDING_DIM == 768
    assert broken.ASSISTANT_BLOCK_MINUTES == 10
    assert pytest.approx(broken.ASSISTANT_RELEVANCE_THRESHOLD) == 0.0


def test_config_validator_model_defaults_to_llm_model(monkeypatch):
    settings = reload_config(monkeypatch, LLM_MODEL="test-llm-model").Config

    assert settings.VALIDATOR_MODEL == "test-llm-model"

    settings = reload_config(
        monkeypatch, LLM_MODEL="test-llm-model", VALIDATOR_MODEL="test-validator-model"
    ).Config
    assert settings.VALIDATOR_MODEL == "test-validator-model"

    settings = reload_config(monkeypatch, LLM_MODEL="", VALIDATOR_MODEL="").Config
    assert settings.VALIDATOR_MODEL is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1", True),
        ("true", True),
        ("TRUE", True),
        ("Yes", True),
        (" on ", True),
        ("0", False),
        ("false", False),
        ("no", False),
        ("off", False),
        ("maybe", False),
        ("", False),
        (None, False),
    ],
)
def test_config_supports_images_parses_boolean(monkeypatch, raw, expected):
    settings = reload_config(monkeypatch, LLM_SUPPORTS_IMAGES=raw).Config

    assert settings.LLM_SUPPORTS_IMAGES is expected


def test_test_config_has_no_llm_key(monkeypatch):
    settings = reload_config(
        monkeypatch,
        LLM_API_KEY="developer-llm-key",
        RERANKER_API_KEY="developer-reranker-key",
    )

    assert settings.Config.LLM_API_KEY == "developer-llm-key"
    assert settings.Config.RERANKER_API_KEY == "developer-reranker-key"
    assert settings.TestConfig.LLM_API_KEY is None
    assert settings.TestConfig.RERANKER_API_KEY is None


def test_config_embedding_base_url_defaults_to_llm_base_url(monkeypatch):
    settings = reload_config(monkeypatch, LLM_BASE_URL="http://127.0.0.1:8083/v1").Config

    assert settings.EMBEDDING_BASE_URL == "http://127.0.0.1:8083/v1"
    assert reload_config(monkeypatch).Config.EMBEDDING_BASE_URL is None


def test_config_embedding_base_url_reads_its_own_variable(monkeypatch):
    settings = reload_config(
        monkeypatch,
        LLM_BASE_URL="http://127.0.0.1:8083/v1",
        EMBEDDING_BASE_URL="http://127.0.0.1:8082/v1",
    ).Config

    assert settings.EMBEDDING_BASE_URL == "http://127.0.0.1:8082/v1"

    only_embedding = reload_config(monkeypatch, EMBEDDING_BASE_URL="http://127.0.0.1:8082/v1")
    assert only_embedding.Config.EMBEDDING_BASE_URL == "http://127.0.0.1:8082/v1"


def test_config_embedding_prefixes_default_to_empty(monkeypatch):
    settings = reload_config(monkeypatch).Config

    assert settings.EMBEDDING_QUERY_PREFIX == ""
    assert settings.EMBEDDING_DOCUMENT_PREFIX == ""


def test_config_embedding_prefixes_keep_trailing_spaces(monkeypatch):
    settings = reload_config(
        monkeypatch,
        EMBEDDING_QUERY_PREFIX="task: search result | query: ",
        EMBEDDING_DOCUMENT_PREFIX="title: {title} | text: ",
    ).Config

    assert settings.EMBEDDING_QUERY_PREFIX == "task: search result | query: "
    assert settings.EMBEDDING_DOCUMENT_PREFIX == "title: {title} | text: "


@pytest.mark.parametrize(("value", "expected"), [(None, False), ("true", True), ("no", False)])
def test_config_reads_whether_to_send_the_embedding_size(monkeypatch, value, expected):
    monkeypatch.delenv("EMBEDDING_SEND_DIMENSIONS", raising=False)
    settings = reload_config(monkeypatch, EMBEDDING_SEND_DIMENSIONS=value)

    assert settings.Config.EMBEDDING_SEND_DIMENSIONS is expected

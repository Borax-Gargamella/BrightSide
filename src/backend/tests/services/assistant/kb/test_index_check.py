"""The check the assistant runs before searching the index of the knowledge base.

The DAO is a fake that answers with the row of `index_build` it was given, a row that was never
saved. Every mismatch disables the assistant with `ExternalServiceError` and leaves in the log what
to do: no build at all, no embedding model configured, a build made with another model or with
another dimension. Only a build that matches the settings comes back.
"""

import logging

import pytest

from errors import ExternalServiceError
from models.index_build import IndexBuild
from services.assistant.kb.index_check import INDEX_SERVICE, REBUILD_COMMAND, check_index
from tests.services.assistant.fakes import SearchlessDao

MODEL = "bge-m3"
"""The embedding model the application is configured with."""

OTHER_MODEL = "text-embedding-3-small"
"""Another model, the one the build of the database was made with."""

DIM = 1024
"""The dimension of the embeddings the application is configured with."""

OTHER_DIM = 768
"""Another dimension, the one the build of the database was made with."""


class FakeDao(SearchlessDao):
    """The DAO of the tests: it answers with the build it was given and writes nothing.

    Args:
        build: The row `get_latest_index_build` returns, None when no build was written.
    """

    def __init__(self, build: IndexBuild | None) -> None:
        self.build = build

    def replace_index(self, nodes, sections, contents, build) -> None:
        raise NotImplementedError

    def get_latest_index_build(self) -> IndexBuild | None:
        return self.build


def build_row(model: str = MODEL, dim: int = DIM) -> IndexBuild:
    """A row of `index_build` that was never saved, with the model and dimension given."""
    return IndexBuild(embedding_model=model, embedding_dim=dim, counts={})


def test_missing_index_disables_assistant(caplog):
    caplog.set_level(logging.ERROR)

    with pytest.raises(ExternalServiceError) as raised:
        check_index(FakeDao(None), MODEL, DIM)

    assert raised.value.service == INDEX_SERVICE
    assert REBUILD_COMMAND in caplog.text


def test_embedding_model_mismatch_disables_assistant(caplog):
    caplog.set_level(logging.ERROR)

    with pytest.raises(ExternalServiceError) as raised:
        check_index(FakeDao(build_row(model=OTHER_MODEL)), MODEL, DIM)

    assert raised.value.service == INDEX_SERVICE


def test_embedding_dimension_mismatch_disables_assistant(caplog):
    caplog.set_level(logging.ERROR)

    with pytest.raises(ExternalServiceError) as raised:
        check_index(FakeDao(build_row(dim=OTHER_DIM)), MODEL, DIM)

    assert raised.value.service == INDEX_SERVICE
    assert str(OTHER_DIM) in caplog.text
    assert str(DIM) in caplog.text


@pytest.mark.parametrize("model", [None, ""])
def test_unconfigured_embedding_model_disables_assistant(caplog, model):
    caplog.set_level(logging.ERROR)

    with pytest.raises(ExternalServiceError) as raised:
        check_index(FakeDao(build_row()), model, DIM)

    assert raised.value.service == INDEX_SERVICE
    assert REBUILD_COMMAND in caplog.text


def test_matching_index_is_returned():
    dao = FakeDao(build_row())

    assert check_index(dao, MODEL, DIM) is dao.build


def test_mismatch_log_says_to_rebuild(caplog):
    caplog.set_level(logging.ERROR)

    with pytest.raises(ExternalServiceError):
        check_index(FakeDao(build_row(model=OTHER_MODEL)), MODEL, DIM)

    assert [record.levelname for record in caplog.records] == ["ERROR"]
    assert OTHER_MODEL in caplog.text
    assert MODEL in caplog.text
    assert REBUILD_COMMAND in caplog.text

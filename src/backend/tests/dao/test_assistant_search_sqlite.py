"""The search channels of `AssistantDAO` refuse the SQLite of the tests: they need pgvector."""

import uuid

import pytest

from dao.assistant_dao import AssistantDAO

VECTOR = [0.0] * 768


def test_search_needs_postgres(database):
    dao = AssistantDAO(database.session)

    with pytest.raises(NotImplementedError, match="needs PostgreSQL with pgvector"):
        dao.dense_search(VECTOR, "structured", "root", 5)

    with pytest.raises(NotImplementedError, match="needs PostgreSQL with pgvector"):
        dao.lexical_search("detrazione pannelli", "root", 5)

    with pytest.raises(NotImplementedError, match="needs PostgreSQL with pgvector"):
        dao.summary_search(VECTOR, "root", 5)


def test_routing_needs_postgres(database):
    dao = AssistantDAO(database.session)

    with pytest.raises(NotImplementedError, match="needs PostgreSQL with pgvector"):
        dao.route_by_description(VECTOR, "root")

    with pytest.raises(NotImplementedError, match="needs PostgreSQL with pgvector"):
        dao.targeted_search(VECTOR, [uuid.uuid4()])

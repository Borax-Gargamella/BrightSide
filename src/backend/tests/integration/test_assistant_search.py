"""The three search channels of `AssistantDAO` on PostgreSQL, on the small index of the fixture."""

from dao.assistant_dao import AssistantDAO
from tests.integration.index_fixture import SUMMARY_AXIS, query, write_small_index


def names(index, hits):
    """The names of the chunks and windows the search gave back, in the order of the hits."""
    return [index.name_of(hit.content_id) for hit in hits]


def test_dense_search_orders_by_cosine(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    hits = dao.dense_search(query("beta_1", "alpha_0", "gamma_1"), "structured", "root", 3)

    assert names(index, hits) == ["beta_1", "alpha_0", "gamma_1"]
    scores = [hit.score for hit in hits]
    assert scores[0] > scores[1] > scores[2]
    assert scores[0] > 0.8


def test_dense_search_respects_profile(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = names(index, dao.dense_search(query("gamma_w", "alpha_w"), "b0", "root", 5))

    assert len(found) == 3, "the three windows of the `b0` profile, and nothing else"
    assert found[:2] == ["gamma_w", "alpha_w"]
    assert all(name.endswith("_w") for name in found)


def test_dense_search_respects_k(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    hits = dao.dense_search(query("beta_1", "alpha_0", "gamma_1"), "structured", "root", 2)

    assert names(index, hits) == ["beta_1", "alpha_0"]


def test_lexical_search_uses_italian_config(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = names(index, dao.lexical_search("detrazione pannelli", "root", 10))

    assert found[0] == "alpha_0", "the chunk with both words ranks first"
    assert "alpha_1" in found, "`detrazione` and `detrazioni` are the same word for the dictionary"
    assert not [name for name in found if name.endswith("_w")], "the lexical channel is structured"


def test_lexical_search_matches_any_word(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    hits = dao.lexical_search("preventivo parolainesistente", "root", 10)

    assert set(names(index, hits)) == {"beta_0", "beta_1"}


def test_lexical_search_empty_query_returns_nothing(pg_database):
    write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    assert dao.lexical_search("il la di", "root", 10) == []


def test_summary_search_only_structured_profile(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = names(
        index, dao.summary_search(query("gamma_0", "beta_1", axes=SUMMARY_AXIS), "root", 10)
    )

    assert found[:2] == ["gamma_0", "beta_1"]
    assert len(found) == 6, "every chunk has a summary vector, the windows have none"
    assert not [name for name in found if name.endswith("_w")]


def test_scope_filters_by_path_prefix(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = names(
        index, dao.dense_search(query("alpha_0", "gamma_0"), "structured", "root.b_set", 10)
    )

    assert found == ["gamma_0", "gamma_1"], "the chunks of the documents of the set, best first"

    found = names(
        index, dao.dense_search(query("beta_0", "alpha_0"), "structured", "root.a_set.d_beta", 10)
    )

    assert set(found) == {"beta_0", "beta_1"}


def test_scope_does_not_match_partial_segment(pg_database):
    write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    assert dao.dense_search(query("alpha_0", "gamma_0"), "structured", "root.a", 10) == []
    assert dao.summary_search(query("gamma_0"), "root.a", 10) == []
    assert dao.lexical_search("preventivo", "root.a", 10) == []


def test_hits_carry_document_and_channel(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)
    alpha = index.nodes["root.a_set.d_alpha"]
    beta = index.nodes["root.a_set.d_beta"]

    dense = dao.dense_search(query("beta_0", "alpha_0"), "structured", "root", 3)
    lexical = dao.lexical_search("preventivo", "root", 10)
    summary = dao.summary_search(query("beta_0", "alpha_0", axes=SUMMARY_AXIS), "root", 2)

    assert names(index, dense) == ["beta_0", "alpha_0", "alpha_1"]
    assert [hit.document_id for hit in dense] == [beta, alpha, alpha]
    assert [hit.channel for hit in dense] == ["dense"] * 3
    assert [hit.document_id for hit in lexical] == [beta, beta]
    assert [hit.channel for hit in lexical] == ["lexical"] * 2
    assert names(index, summary) == ["beta_0", "alpha_0"]
    assert [hit.document_id for hit in summary] == [beta, alpha]
    assert [hit.channel for hit in summary] == ["summary"] * 2

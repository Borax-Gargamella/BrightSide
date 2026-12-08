"""Description routing, targeted search and evidence loading, on the index of the fixture."""

from dao.assistant_dao import AssistantDAO
from models.knowledge_base_content import KnowledgeBaseContent
from tests.integration.index_fixture import (
    DESCRIPTION_AXIS,
    DOCUMENTS,
    WORDS,
    query,
    write_small_index,
)


def names(index, hits):
    """The names of the chunks the search gave back, in the order of the hits."""
    return [index.name_of(hit.content_id) for hit in hits]


def ids(index, rows):
    """The names of the evidence rows, in the order they came back."""
    return [index.name_of(row.content_id) for row in rows]


def test_route_by_description_returns_documents_of_sets(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = dao.route_by_description(
        query("root.a_set.d_beta", "root.b_set", axes=DESCRIPTION_AXIS),
        "root",
        n_documents=1,
        n_sets=1,
    )

    assert found == [index.nodes["root.a_set.d_beta"], index.nodes["root.b_set.d_gamma"]]


def test_route_by_description_without_duplicates(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = dao.route_by_description(
        query("root.a_set.d_beta", "root.b_set", axes=DESCRIPTION_AXIS),
        "root",
        n_documents=3,
        n_sets=2,
    )

    assert len(found) == 3, "the two sets add nothing: their documents were found already"
    assert found[0] == index.nodes["root.a_set.d_beta"], "the closest document comes first"
    assert set(found) == {index.nodes[path] for path in DOCUMENTS}


def test_route_by_description_respects_scope(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = dao.route_by_description(
        query("root.a_set.d_beta", "root.b_set", axes=DESCRIPTION_AXIS), "root.b_set"
    )

    assert found == [index.nodes["root.b_set.d_gamma"]]


def test_route_by_description_without_sets_gives_only_its_documents(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    found = dao.route_by_description(
        query("root.b_set.d_gamma", axes=DESCRIPTION_AXIS), "root", n_documents=1, n_sets=0
    )

    assert found == [index.nodes["root.b_set.d_gamma"]], "`n_sets=0` takes no set"


def test_targeted_search_limits_per_document(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)
    alpha = index.nodes["root.a_set.d_alpha"]
    beta = index.nodes["root.a_set.d_beta"]

    hits = dao.targeted_search(query("alpha_1", "beta_0", "alpha_0"), [alpha, beta], per_document=1)

    assert names(index, hits) == ["alpha_1", "beta_0"]
    assert [hit.document_id for hit in hits] == [alpha, beta]
    assert [hit.channel for hit in hits] == ["targeted", "targeted"]


def test_targeted_search_empty_documents_returns_nothing(pg_database):
    write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    assert dao.targeted_search(query("alpha_1"), []) == []


def test_load_evidence_returns_title_and_topic(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)
    beta = index.nodes["root.a_set.d_beta"]
    alpha = index.nodes["root.a_set.d_alpha"]

    rows = dao.load_evidence([index.contents["beta_1"], index.contents["alpha_w"]])

    assert ids(index, rows) == ["beta_1", "alpha_w"]
    chunk, window = rows
    assert chunk.document_id == beta
    assert chunk.document_title == "Titolo di d_beta"
    assert chunk.heading_path == ["Connessione", "Preventivo"]
    assert chunk.text == WORDS["beta_1"]
    assert chunk.embed_text == WORDS["beta_1"]
    assert (chunk.span_start, chunk.span_end) == (100, 100 + len(WORDS["beta_1"]))
    assert chunk.file == "beta.md"
    assert chunk.index_profile == "structured"
    assert window.document_id == alpha
    assert window.document_title == "Titolo di d_alpha"
    assert window.heading_path == []
    assert window.text == WORDS["alpha_w"]
    assert window.index_profile == "b0"


def test_load_evidence_keeps_requested_order(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    wanted = [index.contents["gamma_1"], index.contents["beta_1"], index.contents["alpha_0"]]
    assert wanted == sorted(wanted, reverse=True), "the reverse of the order they were written in"

    assert ids(index, dao.load_evidence(wanted)) == ["gamma_1", "beta_1", "alpha_0"]


def test_load_evidence_skips_missing_ids(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    rows = dao.load_evidence([index.contents["beta_1"], 999_999, index.contents["alpha_0"]])

    assert ids(index, rows) == ["beta_1", "alpha_0"]


def test_load_evidence_of_nothing_is_nothing(pg_database):
    write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    assert dao.load_evidence([]) == []


def test_search_contents_is_dense_on_b0_windows(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    rows = dao.search_contents(query("beta_w", "gamma_w"), "root", 2)

    assert [row.id for row in rows] == [index.contents["beta_w"], index.contents["gamma_w"]]
    assert all(isinstance(row, KnowledgeBaseContent) for row in rows)
    assert [row.text for row in rows] == [WORDS["beta_w"], WORDS["gamma_w"]]


def test_search_contents_keeps_the_scope(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    rows = dao.search_contents(query("beta_w", "alpha_w"), "root.a_set", 3)

    assert [row.id for row in rows] == [index.contents["beta_w"], index.contents["alpha_w"]]
    assert [row.index_profile for row in rows] == ["b0", "b0"], "gamma_w is out of the scope"
    assert dao.search_contents(query("beta_w"), "root.a", 3) == [], "no window under `root.a`"


def test_load_evidence_carries_the_summary_of_the_chunk(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    chunk, window = dao.load_evidence([index.contents["beta_1"], index.contents["alpha_w"]])

    assert chunk.summary == "Riassunto di beta_1."
    assert window.summary is None


def test_get_source_reads_the_chunk_and_its_document(pg_database):
    index = write_small_index(pg_database.session)
    dao = AssistantDAO(pg_database.session)

    source = dao.get_source(index.contents["beta_1"])

    assert source.content_id == index.contents["beta_1"]
    assert source.document_title == "Titolo di d_beta"
    assert source.document_summary == "Descrizione di root.a_set.d_beta."
    assert source.heading_path == ["Connessione", "Preventivo"]
    assert source.text == WORDS["beta_1"]
    assert source.summary == "Riassunto di beta_1."
    assert source.file.endswith(".md")
    window = dao.get_source(index.contents["alpha_w"])
    assert (window.heading_path, window.summary) == ([], None)
    assert dao.get_source(999_999) is None

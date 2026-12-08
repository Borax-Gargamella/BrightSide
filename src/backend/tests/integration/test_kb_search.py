"""`flask kb search` on a real PostgreSQL, on the small index of the fixture.

Run by `pytest -m postgres` on a throw-away PostgreSQL: without
`TEST_DATABASE_URL` the `pg_database` fixture skips every test of this folder. The retriever is
the real one, on the index `write_small_index` writes; only its two connectors are the fakes of
the unit tests, the embedding answering with the vector of the fixture for the question of the
test and the reranker with a high score for the two texts of the alpha document. The documents of
the fixture are written into `tmp_path`, the folder the retriever checks every text against.
"""

import functools

import kb_cli
from tests.integration.index_fixture import DOCUMENTS, WORDS, query, write_small_index
from tests.services.assistant.fakes import FakeEmbeddingLlm, FakeReranker

QUESTION = "detrazione pannelli"
"""The question asked to the command, the words the first chunk of the alpha document holds."""

SCORES = {WORDS["alpha_0"]: 0.9, WORDS["alpha_1"]: 0.8}
"""The scores the fake reranker gives to the two texts of the alpha document, best first."""


def test_kb_search_on_postgres(pg_app, pg_database, monkeypatch, tmp_path):
    write_small_index(pg_database.session)
    for name in DOCUMENTS.values():
        (tmp_path / f"{name}.md").write_text("\n\n".join(WORDS.values()), encoding="utf-8")
    monkeypatch.setattr(
        kb_cli, "ContentRetriever", functools.partial(kb_cli.ContentRetriever, kb_dir=tmp_path)
    )
    vectors = {QUESTION: query("alpha_0", "alpha_1")}
    monkeypatch.setattr(kb_cli, "LlmClient", lambda: FakeEmbeddingLlm(vectors))
    monkeypatch.setattr(kb_cli, "RerankerClient", lambda: FakeReranker(SCORES))

    result = pg_app.test_cli_runner().invoke(args=["kb", "search", QUESTION, "--threshold", "0"])

    assert result.exit_code == 0, result.output
    assert "S1  0.900  Titolo di d_alpha › Detrazioni › Fotovoltaico" in result.output
    assert WORDS["alpha_0"] in result.output
    assert "S2  0.800  Titolo di d_alpha › Detrazioni › Fotovoltaico" in result.output
    assert WORDS["alpha_1"] in result.output
    assert "candidati: primary" in result.output
    assert "latenze:" in result.output
    assert "reranker non configurato" not in result.output

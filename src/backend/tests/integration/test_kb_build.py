"""`flask kb build` on a real PostgreSQL: the rows of the index, the tsvector, a second build.

Run by `pytest -m postgres` on a throw-away PostgreSQL: without
`TEST_DATABASE_URL` the `pg_database` fixture skips every test of this folder.
"""

from sqlalchemy import func, select, text

import kb_cli
from extensions import db
from models import IndexBuild, KbNode, KbSection, KnowledgeBaseContent
from tests.services.assistant.kb.test_indexer import MODEL
from tests.services.assistant.kb.test_indexer import FakeLlm as IndexerLlm
from tests.test_kb_cli import build_args, small_kb

# A word of the alpha document the Italian dictionary keeps as it is: `lex` must find it.
WORD = "prose"


def _count(model) -> int:
    """How many rows the table of `model` holds."""
    return db.session.execute(select(func.count()).select_from(model)).scalar_one()


def _build(app, tmp_path, monkeypatch):
    """Run the build command on the small knowledge base of the CLI tests."""
    manifest, kb, summaries = small_kb(tmp_path)
    monkeypatch.setattr(kb_cli, "LlmClient", IndexerLlm)
    app.config["EMBEDDING_MODEL"] = MODEL
    return app.test_cli_runner().invoke(args=build_args(manifest, kb, summaries))


def test_kb_build_writes_the_index_on_postgres(pg_app, pg_database, tmp_path, monkeypatch):
    result = _build(pg_app, tmp_path, monkeypatch)

    assert result.exit_code == 0, result.output
    assert _count(KbNode) == 4
    assert _count(KbSection) > 0
    structured = (
        db.session.execute(
            select(KnowledgeBaseContent).where(KnowledgeBaseContent.index_profile == "structured")
        )
        .scalars()
        .all()
    )
    assert structured
    assert all(content.lex is not None for content in structured)
    assert all(content.summary for content in structured)
    found = db.session.execute(
        text(
            "SELECT count(*) FROM knowledge_base_content "
            "WHERE index_profile = 'structured' AND lex @@ plainto_tsquery('italian', :word)"
        ),
        {"word": WORD},
    ).scalar_one()
    assert found >= 1


def test_kb_build_twice_replaces_the_index(pg_app, pg_database, tmp_path, monkeypatch):
    (tmp_path / "first").mkdir()
    (tmp_path / "second").mkdir()
    first = _build(pg_app, tmp_path / "first", monkeypatch)
    counts = (_count(KbNode), _count(KbSection), _count(KnowledgeBaseContent))

    second = _build(pg_app, tmp_path / "second", monkeypatch)

    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output
    assert (_count(KbNode), _count(KbSection), _count(KnowledgeBaseContent)) == counts
    assert _count(IndexBuild) == 2

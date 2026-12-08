"""`replace_index` on a real PostgreSQL: the tsvector, the vectors, the rollback.

Run by `pytest -m postgres` on a throw-away PostgreSQL: without
`TEST_DATABASE_URL` the `pg_database` fixture skips every test of this folder.
"""

import uuid

import pytest

from dao.assistant_dao import AssistantDAO
from errors import DataPersistenceError
from models import IndexBuild, KbNode, KbSection, KnowledgeBaseContent

# Words the Italian dictionary stems: `to_tsvector` must give back the stem, not the word.
EMBED_TEXT = "Le detrazioni fiscali per i pannelli fotovoltaici restano al cinquanta per cento."
STEM = "detrazion"
DIMENSIONS = 768
VECTOR = [0.1] * DIMENSIONS


def _node(path, kind, parent=None, **kwargs):
    """Node of the tree, as the manifest gives it, with the fields every node needs."""
    kwargs.setdefault("title", f"Title of {path}")
    kwargs.setdefault("description", "What this node collects.")
    kwargs.setdefault("description_origin", "approved")
    return KbNode(id=uuid.uuid4(), kind=kind, path=path, parent=parent, **kwargs)


def _section(document, position, level, heading, heading_path, parent=None):
    """Section of a document: level 0 is the preamble, 1 the first heading."""
    return KbSection(
        document=document,
        position=position,
        level=level,
        heading=heading,
        heading_path=heading_path,
        parent=parent,
        span_start=0,
        span_end=120,
        token_count=30,
    )


def _content(document=None, section=None, position=0, **kwargs):
    """Chunk of a document; a chunk without a document is a seed row, not part of an index."""
    kwargs.setdefault("title", "Title of the document")
    kwargs.setdefault("topic", "Heading 1")
    kwargs.setdefault("text", "Text of the chunk.")
    kwargs.setdefault("embed_text", EMBED_TEXT)
    kwargs.setdefault("embedding", VECTOR)
    return KnowledgeBaseContent(document=document, section=section, position=position, **kwargs)


def _build():
    """The row describing one build of the index."""
    return IndexBuild(
        embedding_model="paraphrase-multilingual-mpnet-base-v2",
        embedding_dim=DIMENSIONS,
        counts={"nodes": 3, "sections": 2, "contents": 3},
    )


def _index():
    """One build: root, one set, one document, two sections, three chunks, the build row."""
    root = _node("root", "root")
    area = _node("root.a_installare", "set", parent=root, node_metadata={"area": "A"})
    document = _node("root.a_installare.d_01", "document", parent=area, file="a_installare/d_01.md")
    preamble = _section(document, 0, 0, "", [])
    article = _section(document, 1, 1, "Detrazioni", ["Detrazioni"], parent=preamble)
    contents = [
        _content(document, preamble, 0),
        _content(document, article, 1, summary="A summary.", summary_embedding=VECTOR),
        _content(document, article, 2, index_profile="b0"),
    ]
    return [root, area, document], [preamble, article], contents, _build()


def _counts(pg_database):
    """How many rows each table of the index has now.

    Args:
        pg_database: The test database on PostgreSQL.

    Returns:
        The number of rows of the four tables of the index, by table.
    """
    return {
        "nodes": pg_database.session.query(KbNode).count(),
        "sections": pg_database.session.query(KbSection).count(),
        "contents": pg_database.session.query(KnowledgeBaseContent).count(),
        "builds": pg_database.session.query(IndexBuild).count(),
    }


def test_replace_index_writes_tsvector_and_vectors(pg_database):
    nodes, sections, contents, build = _index()

    AssistantDAO(pg_database.session).replace_index(nodes, sections, contents, build)

    assert _counts(pg_database) == {"nodes": 3, "sections": 2, "contents": 3, "builds": 1}
    stored = pg_database.session.query(KnowledgeBaseContent).all()
    assert all(STEM in content.lex for content in stored), [content.lex for content in stored]
    assert all(len(content.embedding) == DIMENSIONS for content in stored)
    assert all(abs(content.embedding[0] - 0.1) < 1e-6 for content in stored)
    summaries = [content for content in stored if content.summary_embedding]
    assert len(summaries) == 1
    assert len(summaries[0].summary_embedding) == DIMENSIONS


def test_replace_index_replaces_previous_build(pg_database):
    dao = AssistantDAO(pg_database.session)
    dao.replace_index(*_index())
    first = dao.get_latest_index_build()

    dao.replace_index(*_index())
    second = dao.get_latest_index_build()

    assert first is not None and second is not None
    assert first.id != second.id
    assert _counts(pg_database) == {"nodes": 3, "sections": 2, "contents": 3, "builds": 2}


def test_replace_index_rolls_back_on_postgres(pg_database):
    dao = AssistantDAO(pg_database.session)
    dao.replace_index(*_index())
    before = _counts(pg_database)

    nodes, sections, contents, build = _index()
    nodes[1].path = nodes[0].path

    with pytest.raises(DataPersistenceError) as raised:
        dao.replace_index(nodes, sections, contents, build)

    assert raised.value.code == "DATA_PERSISTENCE_ERROR"
    assert _counts(pg_database) == before

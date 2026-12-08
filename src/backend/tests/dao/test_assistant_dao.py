"""`AssistantDAO.replace_index` and `get_latest_index_build`, on the SQLite of the tests."""

import datetime
import uuid

import pytest

from dao.assistant_dao import AssistantDAO
from errors import DataPersistenceError
from models import (
    Answer,
    Conversation,
    IndexBuild,
    KbNode,
    KbSection,
    KnowledgeBaseContent,
    Question,
)

EMBED_TEXT = "Le detrazioni fiscali per il fotovoltaico restano al 50 per cento."
VECTOR = [0.1] * 768
BUILD_MODEL = "paraphrase-multilingual-mpnet-base-v2"
COUNTS = {"nodes": 3, "sections": 2, "contents": 3}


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


def _build(created_at=None):
    """The row describing one build of the index."""
    return IndexBuild(
        embedding_model=BUILD_MODEL,
        embedding_dim=768,
        counts=dict(COUNTS),
        created_at=created_at,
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
        _content(document, article, 1, summary="A summary of the chunk.", summary_embedding=VECTOR),
        _content(document, article, 2, index_profile="b0"),
    ]
    return [root, area, document], [preamble, article], contents, _build()


def _counts(database):
    """How many rows each table of the index has now.

    Args:
        database: The test database.

    Returns:
        The number of rows of the four tables of the index, by table.
    """
    return {
        "nodes": database.session.query(KbNode).count(),
        "sections": database.session.query(KbSection).count(),
        "contents": database.session.query(KnowledgeBaseContent).count(),
        "builds": database.session.query(IndexBuild).count(),
    }


def test_replace_index_writes_nodes_sections_and_contents(database):
    nodes, sections, contents, build = _index()

    AssistantDAO(database.session).replace_index(nodes, sections, contents, build)

    assert _counts(database) == {"nodes": 3, "sections": 2, "contents": 3, "builds": 1}
    root = database.session.query(KbNode).filter_by(path="root").one()
    area = database.session.query(KbNode).filter_by(path="root.a_installare").one()
    document = database.session.query(KbNode).filter_by(path="root.a_installare.d_01").one()
    assert [child.path for child in root.children] == ["root.a_installare"]
    assert area.parent is root
    assert document.parent is area
    assert sorted(section.heading for section in document.sections) == ["", "Detrazioni"]
    assert {content.section for content in document.contents} == set(document.sections)
    assert {content.document for content in document.contents} == {document}
    assert database.session.query(IndexBuild).one().counts == COUNTS


def test_replace_index_replaces_the_previous_index(database):
    dao = AssistantDAO(database.session)
    dao.replace_index(*_index())

    nodes, sections, contents, build = _index()
    dao.replace_index(nodes, sections, contents, build)

    # Only the rows of `index_build` survive a new build: one row per build, one index.
    assert _counts(database) == {"nodes": 3, "sections": 2, "contents": 3, "builds": 2}
    assert {node.id for node in database.session.query(KbNode)} == {node.id for node in nodes}
    assert {section.id for section in database.session.query(KbSection)} == {
        section.id for section in sections
    }
    assert {content.id for content in database.session.query(KnowledgeBaseContent)} == {
        content.id for content in contents
    }
    builds = database.session.query(IndexBuild).order_by(IndexBuild.id).all()
    assert len(builds) == 2
    assert builds[-1].id == build.id
    assert builds[-1].counts == COUNTS


def test_replace_index_keeps_contents_without_document(database):
    seed = _content()
    database.session.add(seed)
    database.session.commit()
    seed_id = seed.id

    AssistantDAO(database.session).replace_index(*_index())

    assert _counts(database)["contents"] == 4
    kept = database.session.query(KnowledgeBaseContent).filter_by(document_id=None).one()
    assert kept.id == seed_id
    assert kept.text == "Text of the chunk."
    assert kept.lex is None, "only the rows of the index get their `lex` computed"


def test_replace_index_drops_citations_of_old_chunks(database):
    dao = AssistantDAO(database.session)
    dao.replace_index(*_index())
    cited = database.session.query(KnowledgeBaseContent).first()
    question = Question(
        text="What is the deduction?",
        conversation=Conversation(screen="home", started_at=datetime.datetime(2026, 1, 1, 12)),
    )
    answer = Answer(text="About 50 per cent.", cited_sources="d_01.md", question=question)
    answer.contents = [cited]
    database.session.add(answer)
    database.session.commit()

    dao.replace_index(*_index())

    kept = database.session.query(Answer).one()
    assert kept.id == answer.id
    assert kept.cited_sources == "d_01.md"
    assert kept.contents == []
    assert database.session.query(Question).one().answer is kept
    assert _counts(database)["contents"] == 3


def test_replace_index_rolls_back_on_failure(database):
    dao = AssistantDAO(database.session)
    dao.replace_index(*_index())
    before = _counts(database)

    nodes, sections, contents, build = _index()
    contents[0].index_profile = "semantic"

    with pytest.raises(DataPersistenceError) as raised:
        dao.replace_index(nodes, sections, contents, build)

    assert raised.value.code == "DATA_PERSISTENCE_ERROR"
    assert _counts(database) == before


def test_lex_is_the_embed_text_on_sqlite(database):
    nodes, sections, contents, build = _index()

    AssistantDAO(database.session).replace_index(nodes, sections, contents, build)

    stored = database.session.query(KnowledgeBaseContent).all()
    assert len(stored) == 3
    assert {content.lex for content in stored} == {EMBED_TEXT}
    assert {content.embed_text for content in stored} == {EMBED_TEXT}


def test_get_latest_index_build(database):
    dao = AssistantDAO(database.session)
    older = _build(datetime.datetime(2026, 1, 1, 10, 0))
    first = _build(datetime.datetime(2026, 1, 1, 12, 0))
    tied = _build(datetime.datetime(2026, 1, 1, 12, 0))
    database.session.add_all([older, first, tied])
    database.session.commit()

    assert dao.get_latest_index_build().id == tied.id


def test_get_latest_index_build_without_builds_is_none(database):
    assert AssistantDAO(database.session).get_latest_index_build() is None

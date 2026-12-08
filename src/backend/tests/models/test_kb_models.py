import uuid

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from models import IndexBuild, KbNode, KbSection, KnowledgeBaseContent


def _node(path, kind, parent=None, **kwargs):
    """Node of the manifest tree, with the fields every node has and the extras as keywords."""
    kwargs.setdefault("title", f"Title of {path}")
    kwargs.setdefault("description", "What this node collects.")
    kwargs.setdefault("description_origin", "approved")
    return KbNode(id=uuid.uuid4(), kind=kind, path=path, parent=parent, **kwargs)


def _section(document, position, level, heading, heading_path, parent=None):
    """Section of a document: level 0 is the preamble, 1 to 6 the level of the heading."""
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


def test_kb_node_tree_relations(database):
    root = _node("root", "root")
    second_area = _node("root.b_vendita", "set", parent=root, node_metadata={"area": "B"})
    first_area = _node(
        "root.a_installare",
        "set",
        parent=root,
        node_metadata={"area": "A"},
        description_embedding=[0.5, 0.25],
    )
    document = _node(
        "root.a_installare.d_01",
        "document",
        parent=first_area,
        file="a_installare/d_01.md",
        description_embedding=[0.1, 0.2],
    )
    database.session.add_all([root, first_area, second_area, document])
    database.session.commit()
    database.session.expire_all()

    saved_root = database.session.query(KbNode).filter_by(path="root").one()
    assert saved_root.kind == "root"
    assert saved_root.parent is None
    assert saved_root.node_metadata == {}
    assert saved_root.file is None
    assert saved_root.description_embedding is None
    assert [child.path for child in saved_root.children] == ["root.a_installare", "root.b_vendita"]
    saved_area = database.session.query(KbNode).filter_by(path="root.a_installare").one()
    assert saved_area.parent is saved_root
    assert saved_area.node_metadata == {"area": "A"}
    assert saved_area.description_embedding == [0.5, 0.25]
    assert [child.path for child in saved_area.children] == ["root.a_installare.d_01"]
    saved_document = database.session.query(KbNode).filter_by(path="root.a_installare.d_01").one()
    assert saved_document.id == document.id
    assert saved_document.parent is saved_area
    assert saved_document.file == "a_installare/d_01.md"
    assert saved_document.description_embedding == [0.1, 0.2]


def test_kb_node_path_is_unique(database):
    database.session.add(_node("root", "root"))
    database.session.commit()

    database.session.add(_node("root", "set"))
    with pytest.raises(IntegrityError):
        database.session.commit()


def test_kb_node_kind_is_checked(database):
    root = _node("root", "root")
    database.session.add(root)
    database.session.commit()

    database.session.add(_node("root.a_installare", "folder", parent=root))
    with pytest.raises(IntegrityError):
        database.session.commit()


def test_kb_node_metadata_column_is_named_metadata(database):
    database.session.add(_node("root", "root", node_metadata={"area": "A", "number": "01"}))
    database.session.commit()
    database.session.expire_all()

    columns = {column["name"] for column in inspect(database.engine).get_columns("kb_node")}
    assert "metadata" in columns
    assert "node_metadata" not in columns
    assert database.session.query(KbNode).one().node_metadata == {"area": "A", "number": "01"}


def test_kb_section_belongs_to_document(database):
    document = _node("root.a_installare.d_01", "document", file="a_installare/d_01.md")
    section = _section(document, 0, 0, "", [])
    database.session.add_all([document, section])
    database.session.commit()
    database.session.expire_all()

    saved = database.session.query(KbSection).one()
    assert saved.document is document
    assert saved.document_id == document.id
    assert saved.parent is None
    assert saved.document.sections == [saved]


def test_kb_section_nesting_and_heading_path(database):
    document = _node("root.a_installare.d_01", "document", file="a_installare/d_01.md")
    preamble = _section(document, 0, 0, "", [])
    article = _section(document, 1, 1, "Articolo 1", ["Articolo 1"])
    comma = _section(document, 2, 2, "Comma 1", ["Articolo 1", "Comma 1"], parent=article)
    database.session.add_all([document, preamble, article, comma])
    database.session.commit()
    database.session.expire_all()

    saved_article = database.session.query(KbSection).filter_by(position=1).one()
    saved_comma = database.session.query(KbSection).filter_by(position=2).one()
    assert saved_article.level == 1
    assert saved_article.parent is None
    assert saved_article.children == [saved_comma]
    assert saved_comma.parent is saved_article
    assert saved_comma.heading == "Comma 1"
    assert saved_comma.heading_path == ["Articolo 1", "Comma 1"]
    saved_preamble = database.session.query(KbSection).filter_by(position=0).one()
    assert saved_preamble.heading == ""
    assert saved_preamble.heading_path == []


def test_kb_section_position_is_unique_per_document(database):
    first = _node("root.a_installare.d_01", "document")
    second = _node("root.a_installare.d_02", "document")
    database.session.add_all([_section(first, 0, 0, "", []), _section(second, 0, 0, "", [])])
    database.session.commit()

    database.session.add(_section(first, 0, 1, "Articolo 1", ["Articolo 1"]))
    with pytest.raises(IntegrityError):
        database.session.commit()


def test_index_build_records_model(database):
    build = IndexBuild(
        embedding_model="paraphrase-multilingual-mpnet-base-v2",
        embedding_dim=768,
        counts={"lexical": 1204, "vector": 1204, "total": 1204},
    )
    database.session.add(build)
    database.session.commit()
    database.session.expire_all()

    saved = database.session.query(IndexBuild).one()
    assert saved.created_at is not None
    assert saved.embedding_model == "paraphrase-multilingual-mpnet-base-v2"
    assert saved.embedding_dim == 768
    assert saved.counts == {"lexical": 1204, "vector": 1204, "total": 1204}


def test_deleting_a_document_deletes_its_sections(database):
    document = _node("root.a_installare.d_01", "document", file="a_installare/d_01.md")
    article = _section(document, 0, 1, "Articolo 1", ["Articolo 1"])
    comma = _section(document, 1, 2, "Comma 1", ["Articolo 1", "Comma 1"], parent=article)
    database.session.add_all([document, article, comma])
    database.session.commit()
    assert database.session.query(KbSection).count() == 2

    database.session.delete(document)
    database.session.commit()

    assert database.session.query(KbNode).one_or_none() is None
    assert database.session.query(KbSection).count() == 0


def _content(document=None, section=None, **kwargs):
    """Chunk of a document, with the fields the RAD gives and the new ones as keywords."""
    kwargs.setdefault("title", "Title of the document")
    kwargs.setdefault("topic", "Heading 1 › Heading 2")
    kwargs.setdefault("text", "Text of the chunk.")
    return KnowledgeBaseContent(document=document, section=section, **kwargs)


def test_knowledge_base_content_keeps_rad_attributes(database):
    content = KnowledgeBaseContent(
        title="Renewable energy communities",
        topic="Communities › How they work",
        text="A community shares the energy its plants produce.",
        embedding=[0.5] * 768,
    )
    database.session.add(content)
    database.session.commit()
    database.session.expire_all()

    saved = database.session.query(KnowledgeBaseContent).one()
    assert saved.title == "Renewable energy communities"
    assert saved.topic == "Communities › How they work"
    assert saved.text == "A community shares the energy its plants produce."
    assert saved.embedding == [0.5] * 768
    assert saved.index_profile == "structured"
    assert saved.document is None
    assert saved.section is None
    assert saved.position is None
    assert saved.embed_text is None
    assert saved.token_count is None
    assert saved.span_start is None
    assert saved.span_end is None
    assert saved.lex is None
    assert saved.summary is None
    assert saved.summary_embedding is None
    assert saved.content_hash is None


def test_content_belongs_to_document_and_section(database):
    document = _node("root.a_installare.d_01", "document", file="a_installare/d_01.md")
    section = _section(document, 0, 1, "Article 1", ["Article 1"])
    content = _content(document=document, section=section, position=0)
    database.session.add_all([document, section, content])
    database.session.commit()
    database.session.expire_all()

    saved = database.session.query(KnowledgeBaseContent).one()
    assert saved.document is document
    assert saved.document_id == document.id
    assert saved.section is section
    assert saved.section_id == section.id
    assert document.contents == [saved]
    assert section.contents == [saved]


def test_b0_content_has_no_section(database):
    document = _node("root.a_installare.d_01", "document", file="a_installare/d_01.md")
    section = _section(document, 0, 1, "Article 1", ["Article 1"])
    structured = _content(document=document, section=section, position=0)
    baseline = _content(document=document, position=0, index_profile="b0")
    database.session.add_all([document, section, structured, baseline])
    database.session.commit()
    database.session.expire_all()

    saved = {content.id: content for content in database.session.query(KnowledgeBaseContent)}
    assert saved[structured.id].index_profile == "structured"
    assert saved[structured.id].section is section
    assert saved[baseline.id].index_profile == "b0"
    assert saved[baseline.id].document is document
    assert saved[baseline.id].section is None
    assert saved[baseline.id].section_id is None
    assert {content.id for content in document.contents} == {structured.id, baseline.id}
    assert section.contents == [saved[structured.id]]


def test_index_profile_is_checked(database):
    for profile in ("structured", "b0"):
        database.session.add(_content(index_profile=profile))
    database.session.commit()

    database.session.add(_content(index_profile="semantic"))
    with pytest.raises(IntegrityError):
        database.session.commit()


def test_content_hash_and_summary_are_stored(database):
    content = _content(
        embed_text="Document: Title of the document\nSection: Heading 1\n\nText of the chunk.",
        content_hash="a" * 64,
        summary="The chunk explains how a community shares the energy it produces.",
        summary_embedding=[0.25] * 768,
        lex="'commun':2 'energi':6",
        token_count=42,
        span_start=120,
        span_end=560,
        position=3,
    )
    database.session.add(content)
    database.session.commit()
    database.session.expire_all()

    saved = database.session.query(KnowledgeBaseContent).one()
    assert saved.content_hash == "a" * 64
    assert saved.summary == "The chunk explains how a community shares the energy it produces."
    assert saved.summary_embedding == [0.25] * 768
    assert saved.lex == "'commun':2 'energi':6"
    assert saved.token_count == 42
    assert (saved.span_start, saved.span_end) == (120, 560)
    assert saved.position == 3

    indexed = {
        tuple(index["column_names"])
        for index in inspect(database.engine).get_indexes("knowledge_base_content")
    }
    assert ("document_id",) in indexed
    assert ("content_hash",) in indexed

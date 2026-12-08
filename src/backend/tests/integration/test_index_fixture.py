"""The small index of the search tests: what it writes and the order its vectors give."""

from sqlalchemy import text

from models import KbNode, KnowledgeBaseContent
from tests.integration.index_fixture import (
    CHUNKS,
    DOCUMENTS,
    WINDOWS,
    query,
    write_small_index,
)


def test_small_index_writes_every_row(pg_database):
    index = write_small_index(pg_database.session)

    assert set(index.contents) == set(CHUNKS + WINDOWS)
    assert pg_database.session.query(KbNode).count() == 6
    assert pg_database.session.query(KnowledgeBaseContent).count() == 9
    assert set(index.sections) == {short for short in DOCUMENTS.values()}
    assert all(content.lex for content in pg_database.session.query(KnowledgeBaseContent))


def test_small_index_query_vector_gives_the_order_asked(pg_database):
    index = write_small_index(pg_database.session)

    rows = (
        pg_database.session.execute(
            text(
                "SELECT id FROM knowledge_base_content WHERE index_profile = 'structured' "
                "ORDER BY embedding <=> CAST(:v AS vector), id LIMIT 2"
            ),
            {"v": str(query("beta_1", "alpha_0"))},
        )
        .scalars()
        .all()
    )

    assert [index.name_of(row) for row in rows] == ["beta_1", "alpha_0"]

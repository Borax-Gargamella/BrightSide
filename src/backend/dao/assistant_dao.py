"""SQLAlchemy implementation of `AssistantDAOInterface`."""

import datetime
import uuid
from collections.abc import Iterable

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session, scoped_session

from dao.assistant_dao_interface import AssistantDAOInterface, EvidenceRow, Hit, SourceRow
from dao.base import transaction
from extensions import db
from models.answer import Answer
from models.associations import answer_content
from models.conversation import Conversation
from models.index_build import IndexBuild
from models.kb_node import KbNode
from models.kb_section import KbSection
from models.knowledge_base_content import KnowledgeBaseContent
from models.office_contact import OfficeContact
from models.question import Question
from models.static_faq import StaticFaq

# How `replace_index` fills the lexical channel, one `UPDATE` over the rows of the index:
# PostgreSQL stems the text with the Italian dictionary, the same the search queries; any
# other database, the SQLite of the tests, has no full-text index and keeps the plain text.
LEX_EXPRESSIONS = {"postgresql": "to_tsvector('italian', embed_text)"}
PLAIN_LEX_EXPRESSION = "embed_text"

# The three search channels of the assistant are PostgreSQL only: pgvector for the two vector
# ones, the full-text search with the Italian dictionary for the lexical one. They share the
# scope, the node the search is limited to with its subtree: the dot of the prefix is what
# keeps `root.a` out of `root.a_set`.
SCOPE_JOIN = "JOIN kb_node n ON n.id = c.document_id"
SCOPE_FILTER = "AND (n.path = :scope OR n.path LIKE :scope_prefix)"

LEX_QUERY_EXPRESSION = (
    "CAST(replace(CAST(plainto_tsquery('italian', :q) AS text), '&', '|') AS tsquery)"
)
"""The lexical query as PostgreSQL should see it: the words in `OR`, one of them is enough."""


def _vector_sql(column: str) -> str:
    """The SQL of a vector channel, ordered by cosine distance on the given column.

    Args:
        column: The embedding column to order by, qualified with the `c` alias.

    Returns:
        str: The query, with the bind parameters `v`, `profile`, `scope`, `scope_prefix`, `k`.
    """
    distance = f"{column} <=> CAST(:v AS vector)"
    return (
        f"SELECT c.id AS content_id, c.document_id AS document_id, 1 - ({distance}) AS score "
        "FROM knowledge_base_content c "
        f"{SCOPE_JOIN} "
        "WHERE c.index_profile = :profile "
        f"AND {column} IS NOT NULL "
        f"{SCOPE_FILTER} "
        f"ORDER BY {distance}, c.id "
        "LIMIT :k"
    )


DENSE_SQL = _vector_sql("c.embedding")
SUMMARY_SQL = _vector_sql("c.summary_embedding")

LEXICAL_SQL = (
    "SELECT c.id AS content_id, c.document_id AS document_id, "
    f"ts_rank_cd(c.lex, {LEX_QUERY_EXPRESSION}) AS score "
    "FROM knowledge_base_content c "
    f"{SCOPE_JOIN} "
    "WHERE c.index_profile = 'structured' "
    f"AND c.lex @@ {LEX_QUERY_EXPRESSION} "
    f"{SCOPE_FILTER} "
    f"ORDER BY ts_rank_cd(c.lex, {LEX_QUERY_EXPRESSION}) DESC, c.id "
    "LIMIT :k"
)

ROUTE_SQL = (
    "SELECT n.id AS node_id "
    "FROM kb_node n "
    "WHERE n.kind = :kind "
    "AND n.description_embedding IS NOT NULL "
    f"{SCOPE_FILTER} "
    f"ORDER BY n.description_embedding <=> CAST(:v AS vector), n.path "
    "LIMIT :k"
)
"""The nodes of one kind closest to the query vector by description, inside the scope."""

SET_CHILDREN_SQL = (
    "SELECT n.id AS node_id "
    "FROM kb_node n "
    "WHERE n.kind = 'document' "
    "AND n.parent_id = ANY(CAST(:node_ids AS uuid[])) "
    "ORDER BY n.path"
)
"""The document children of the given nodes, ordered by `path`."""

EMBEDDING_DISTANCE = "c.embedding <=> CAST(:v AS vector)"
"""The cosine distance of the text vector of a chunk from the query vector."""

TARGETED_SQL = (
    "SELECT best.content_id, best.document_id, best.score "
    "FROM ("
    "    SELECT c.id AS content_id, c.document_id AS document_id,"
    f"        1 - ({EMBEDDING_DISTANCE}) AS score,"
    f"        ROW_NUMBER() OVER (PARTITION BY c.document_id ORDER BY {EMBEDDING_DISTANCE}, c.id)"
    "            AS rn"
    "    FROM knowledge_base_content c"
    "    WHERE c.index_profile = 'structured'"
    "    AND c.embedding IS NOT NULL"
    "    AND c.document_id = ANY(CAST(:document_ids AS uuid[]))"
    ") AS best "
    "WHERE best.rn <= :per_document "
    "ORDER BY best.score DESC, best.content_id"
)
"""The best `per_document` chunks of each of the given documents, best first over all of them."""


class AssistantDAO(AssistantDAOInterface):
    """Database access of the AI Assistant Management subsystem.

    Entities (SDD 3.2.2): `Conversation`, `Question`, `Answer`, `KnowledgeBaseContent`,
    `OfficeContact`, `StaticFaq`, and the pgvector search on the knowledge base.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session

    def replace_index(
        self,
        nodes: list[KbNode],
        sections: list[KbSection],
        contents: list[KnowledgeBaseContent],
        build: IndexBuild,
    ) -> None:
        """Write a whole build of the index of the knowledge base, as one transaction.

        The old index goes away (`_erase_index`), then the new one is added in the order the
        foreign keys want: nodes, sections, contents, with a flush between them so that each
        row is there before another one points at it, and the row of the build with it. The
        lexical channel is filled last, when the rows it computes are in the database.

        Args:
            nodes: Every node of the tree, the root, the sets and the documents.
            sections: Every section of the documents of `nodes`.
            contents: Every chunk of the index, with its embeddings.
            build: The row describing this build.

        Raises:
            DataPersistenceError: The database refused the writes, and the index written by
                the build before this one is still the one in force.
        """
        with transaction(self.session) as session:
            self._erase_index(session)

            session.add_all(nodes)
            session.flush()
            session.add_all(sections)
            session.flush()
            session.add_all(contents)
            session.add(build)
            session.flush()

            self._write_lex(session)

    def get_latest_index_build(self) -> IndexBuild | None:
        """Return the build of the index in force, the last one that was written.

        Returns:
            The row of `index_build` with the newest `created_at`, the one with the higher
            `id` when two were created in the same instant; None when no build was written.
        """
        latest = (
            select(IndexBuild).order_by(IndexBuild.created_at.desc(), IndexBuild.id.desc()).limit(1)
        )
        return self.session.execute(latest).scalar_one_or_none()

    def dense_search(self, vector: list[float], profile: str, scope_path: str, k: int) -> list[Hit]:
        """The closest contents of the index to `vector`, by cosine distance.

        Args:
            vector: The query vector, of the dimension of the index.
            profile: Only the contents written with this `index_profile` are candidates.
            scope_path: The node of the tree the search is limited to, with its subtree.
            k: How many candidates to return, at most.

        Returns:
            The candidates best first, the score being `1 - cosine distance`; the ties are
            broken by `id`, so the same search always gives the same order.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """
        self._require_postgres("dense_search")
        params = self._scope_params(scope_path, k) | {"v": str(vector), "profile": profile}
        return self._hits(DENSE_SQL, "dense", params)

    def lexical_search(self, query: str, scope_path: str, k: int) -> list[Hit]:
        """The contents of the `structured` profile the words of `query` match.

        The words are searched in `OR`, one of them is enough; a query made only of stopwords
        matches nothing, and that is not an error.

        Args:
            query: The words to look for.
            scope_path: The node of the tree the search is limited to, with its subtree.
            k: How many candidates to return, at most.

        Returns:
            The candidates best first by `ts_rank_cd`; the ties are broken by `id`.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """
        self._require_postgres("lexical_search")
        params = self._scope_params(scope_path, k) | {"q": query}
        return self._hits(LEXICAL_SQL, "lexical", params)

    def summary_search(self, vector: list[float], scope_path: str, k: int) -> list[Hit]:
        """The closest `structured` contents to `vector`, by the vector of their summary.

        Args:
            vector: The query vector, of the dimension of the index.
            scope_path: The node of the tree the search is limited to, with its subtree.
            k: How many candidates to return, at most.

        Returns:
            The candidates best first, the score being `1 - cosine distance` on the summary
            vector; the ties are broken by `id`.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """
        self._require_postgres("summary_search")
        params = self._scope_params(scope_path, k) | {"v": str(vector), "profile": "structured"}
        return self._hits(SUMMARY_SQL, "summary", params)

    def route_by_description(
        self, vector: list[float], scope_path: str, n_documents: int = 5, n_sets: int = 3
    ) -> list[uuid.UUID]:
        """The documents the question is about, by the description vectors of the tree.

        Two runs of `ROUTE_SQL`, the documents and the sets of the scope closest to `vector`;
        the children of the sets found join the documents found directly, without duplicates.

        Args:
            vector: The query vector, of the dimension of the index.
            scope_path: The node of the tree the search is limited to, with its subtree.
            n_documents: How many documents to take, at most.
            n_sets: How many sets to take, at most.

        Returns:
            The ids of the documents: the ones found directly, in the order they were found,
            then the children of the sets found, ordered by `path`.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """
        self._require_postgres("route_by_description")
        params = self._scope_params(scope_path, n_documents) | {
            "v": str(vector),
            "kind": "document",
        }
        documents = self._node_ids(ROUTE_SQL, params)

        params = self._scope_params(scope_path, n_sets) | {"v": str(vector), "kind": "set"}
        sets = self._node_ids(ROUTE_SQL, params)
        if not sets:
            return documents

        found = set(documents)
        children = self._node_ids(
            SET_CHILDREN_SQL, {"node_ids": [str(node_id) for node_id in sets]}
        )
        return documents + [node_id for node_id in children if node_id not in found]

    def targeted_search(
        self, vector: list[float], document_ids: list[uuid.UUID], per_document: int = 20
    ) -> list[Hit]:
        """The best `structured` chunks of the given documents, `per_document` of each.

        The `ROW_NUMBER` of `TARGETED_SQL` keeps the best `per_document` of every document, the
        outer `ORDER BY` puts them all best first; nothing is asked to the database when there
        is no document to search.

        Args:
            vector: The query vector, of the dimension of the index.
            document_ids: The documents to search; an empty list searches nothing.
            per_document: How many chunks of each document to keep, at most.

        Returns:
            The candidates best first, the score being `1 - cosine distance`; the ties are
            broken by `id`.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """
        self._require_postgres("targeted_search")
        if not document_ids:
            return []

        params = {
            "v": str(vector),
            "document_ids": [str(document_id) for document_id in document_ids],
            "per_document": per_document,
        }
        return self._hits(TARGETED_SQL, "targeted", params)

    def load_evidence(self, content_ids: list[int]) -> list[EvidenceRow]:
        """What the retrieval needs to build an evidence for each content it kept.

        One read of the contents with their document and their section, whatever the database
        is; the rows are then put back in the order the retrieval asked for.

        Args:
            content_ids: The ids of the contents, in the order the retrieval wants them.

        Returns:
            One row per id, in the same order; the ids that are not in the index are skipped.
        """
        if not content_ids:
            return []

        # Only the columns the evidence needs: the vectors and the tsvector stay in the database.
        rows = self.session.execute(
            select(
                KnowledgeBaseContent.id,
                KbNode.id,
                KbNode.title,
                KbSection.heading_path,
                KnowledgeBaseContent.text,
                KnowledgeBaseContent.embed_text,
                KnowledgeBaseContent.span_start,
                KnowledgeBaseContent.span_end,
                KbNode.file,
                KnowledgeBaseContent.index_profile,
                KnowledgeBaseContent.summary,
            )
            .join(KbNode, KbNode.id == KnowledgeBaseContent.document_id)
            .outerjoin(KbSection, KbSection.id == KnowledgeBaseContent.section_id)
            .where(KnowledgeBaseContent.id.in_(content_ids))
        ).all()
        found = {row[0]: row for row in rows}

        evidence = []
        for content_id in content_ids:
            row = found.get(content_id)
            if row is None:
                continue
            (
                content,
                document,
                title,
                heading_path,
                text_,
                embed_text,
                start,
                end,
                file,
                profile,
                summary,
            ) = row
            evidence.append(
                EvidenceRow(
                    content_id=content,
                    document_id=document,
                    document_title=title,
                    heading_path=list(heading_path) if heading_path is not None else [],
                    text=text_,
                    embed_text=embed_text,
                    span_start=start,
                    span_end=end,
                    file=file,
                    index_profile=profile,
                    summary=summary,
                )
            )
        return evidence

    def search_contents(
        self, question_vector: list[float], scope_path: str, k: int
    ) -> list[KnowledgeBaseContent]:
        """The closest `b0` windows to `question_vector`, as the models of the index.

        Args:
            question_vector: The vector of the question, of the dimension of the index.
            scope_path: The node of the tree the search is limited to, with its subtree.
            k: How many contents to return, at most.

        Returns:
            The contents of the `dense_search` on the `b0` profile, in the order it gives them;
            the ids that are not in the index are skipped.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """
        hits = self.dense_search(question_vector, "b0", scope_path, k)
        if not hits:
            return []

        rows = self.session.execute(
            select(KnowledgeBaseContent).where(
                KnowledgeBaseContent.id.in_([hit.content_id for hit in hits])
            )
        ).scalars()
        found = {row.id: row for row in rows.all()}
        return [found[hit.content_id] for hit in hits if hit.content_id in found]

    def _erase_index(self, session: Session | scoped_session) -> None:
        """Delete everything the previous build wrote, from the children up to the parents.

        The citations go first: their link to `knowledge_base_content` is the only one without
        a cascade, and the answers of the past keep their sources in their own text
        (`Answer.cited_sources`), so a link to a chunk that is about to disappear is worth
        nothing. Then the contents of the index, the ones with a document, then the sections
        and the nodes; the rows of `knowledge_base_content` without a document, the seed ones,
        are not the index and stay where they are.

        Each `DELETE` takes the whole table it is about, so the children of a node go with
        their parent by the `ON DELETE CASCADE` of the models on PostgreSQL, and go with it on
        SQLite too, where the foreign keys are not enforced at all: no walk of the tree by
        depth of `path`, which would only work on one of the two databases.

        Args:
            session: The session of the transaction of `replace_index`.
        """
        index_contents = select(KnowledgeBaseContent.id).where(
            KnowledgeBaseContent.document_id.is_not(None)
        )
        session.execute(
            delete(answer_content).where(answer_content.c.content_id.in_(index_contents))
        )
        session.execute(
            delete(KnowledgeBaseContent).where(KnowledgeBaseContent.document_id.is_not(None))
        )
        session.execute(delete(KbSection))
        session.execute(delete(KbNode))

    def _write_lex(self, session: Session | scoped_session) -> None:
        """Fill the lexical channel of the contents of the index with one `UPDATE`.

        PostgreSQL computes it with `to_tsvector` and the Italian dictionary, the same the
        search will query; any other database, the SQLite of the tests, has no full-text
        index and keeps the plain `embed_text`. Both are the one statement below, only the
        expression on the right of the `SET` changes with the dialect.

        Args:
            session: The session of the transaction, with the rows of the index flushed.
        """
        expression = LEX_EXPRESSIONS.get(session.get_bind().dialect.name, PLAIN_LEX_EXPRESSION)
        session.execute(
            text(
                "UPDATE knowledge_base_content "
                f"SET lex = {expression} "
                "WHERE document_id IS NOT NULL"
            )
        )

    def _require_postgres(self, method: str) -> None:
        """Stop a search that needs pgvector when the database is another one.

        Args:
            method: The name of the searching method, for the message.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """
        if self.session.get_bind().dialect.name != "postgresql":
            raise NotImplementedError(f"{method} needs PostgreSQL with pgvector")

    def _scope_params(self, scope_path: str, k: int) -> dict[str, object]:
        """The bind parameters of the scope, the same for every channel.

        The node itself and its subtree; the dot of the prefix is what keeps a node whose path
        starts with the same letters, `root.a_set`, out of the scope `root.a`.

        Args:
            scope_path: The path of the node the search is limited to.
            k: How many candidates to return, at most.

        Returns:
            The bind parameters, to be completed with the ones of the single channel.
        """
        return {"scope": scope_path, "scope_prefix": f"{scope_path}.%", "k": k}

    def _hits(self, sql: str, channel: str, params: dict[str, object]) -> list[Hit]:
        """Run one search query on PostgreSQL and give back its candidates.

        Args:
            sql: The query, with the bind parameters given below.
            channel: The channel the candidates come from, put in each of them.
            params: The bind parameters of the query.

        Returns:
            One `Hit` per row, in the order the query gives them.
        """
        rows = self.session.execute(text(sql), params).all()
        return [
            Hit(
                content_id=row.content_id,
                document_id=row.document_id,
                score=float(row.score),
                channel=channel,
            )
            for row in rows
        ]

    def _node_ids(self, sql: str, params: dict[str, object]) -> list[uuid.UUID]:
        """Run one query of the tree and give back the ids of the nodes it found.

        Args:
            sql: The query, giving one column `node_id` of node ids.
            params: The bind parameters of the query.

        Returns:
            The ids, in the order the query gives them.
        """
        rows = self.session.execute(text(sql), params).all()
        return [
            node_id if isinstance(node_id, uuid.UUID) else uuid.UUID(str(node_id))
            for (node_id,) in rows
        ]

    def get_or_create_conversation(
        self,
        owner_key: str,
        screen: str,
        field: str | None,
        now: datetime.datetime,
    ) -> Conversation:
        """The conversation of `owner_key`, created with `started_at=now` when it is missing.

        The one that is already there is found by its `owner_key` and only gets the screen and
        the field it was opened from this time, which are the context of the last opening; the
        moment it started at, the warnings and the limits stay as they are.

        Args:
            owner_key: The key the conversation of the user is found again by.
            screen: The screen the assistant was opened from.
            field: The field the help icon was clicked on, None when it was a screen.
            now: When the conversation starts; only used when it is created.

        Returns:
            The conversation of `owner_key`, the one found or the one just created.

        Raises:
            DataPersistenceError: The database refused the write.
        """
        with transaction(self.session) as session:
            conversation = session.execute(
                select(Conversation).where(Conversation.owner_key == owner_key)
            ).scalar_one_or_none()
            if conversation is None:
                conversation = Conversation(
                    owner_key=owner_key,
                    screen=screen,
                    source_field=field,
                    started_at=now,
                )
                session.add(conversation)
            else:
                conversation.screen = screen
                conversation.source_field = field
        return conversation

    def add_to_conversation(
        self,
        conversation: Conversation,
        question: Question,
        answer: Answer | None = None,
        content_ids: Iterable[int] = (),
        max_exchanges: int = 50,
    ) -> Question:
        """Add one exchange to the conversation, keeping only the last `max_exchanges`.

        The question goes in with its answer, when there is one, and the `contents` of the
        answer become the citation rows of the `content_ids` that are in the index: the ids of
        the contents that are not there are simply dropped. The exchange is flushed before the
        trimming, so that it is there like every other one when the oldest go away.

        Args:
            conversation: The conversation the exchange belongs to.
            question: The question to add, with the moment it was asked at.
            answer: The answer to go with it, None when the question has none.
            content_ids: The ids of the contents the answer cites.
            max_exchanges: How many exchanges the conversation keeps, the newest ones.

        Returns:
            The question that was added, with its answer.

        Raises:
            DataPersistenceError: The database refused the writes.
        """
        with transaction(self.session) as session:
            question.conversation = conversation
            if answer is not None:
                answer.question = question
                # The question is not in the session yet: no autoflush while reading the index.
                with session.no_autoflush:
                    answer.contents = self._cited_contents(session, content_ids)
            session.add(question)
            session.flush()

            exchanges = self._ordered_exchanges(session, conversation)
            excess = len(exchanges) - max_exchanges
            if excess > 0:
                self._delete_exchanges(session, exchanges[:excess])
        return question

    def list_exchanges(self, conversation: Conversation) -> list[Question]:
        """The exchanges of the conversation, oldest first.

        Args:
            conversation: The conversation to read.

        Returns:
            Its questions by `asked_at` and then by `id`, each with its answer when it has one.
        """
        return self._ordered_exchanges(self.session, conversation)

    def clear_exchanges(self, conversation: Conversation) -> None:
        """Delete every question and answer of the conversation, citation rows included.

        What the conversation keeps is the state of the user, not the conversation: warnings,
        `blocked_until`, `rate_window_start` and `rate_count` are left exactly as they are.

        Args:
            conversation: The conversation to clear.

        Raises:
            DataPersistenceError: The database refused the writes.
        """
        with transaction(self.session) as session:
            self._delete_exchanges(session, self._ordered_exchanges(session, conversation))

    def save_conversation_state(self, conversation: Conversation) -> None:
        """Commit what was changed on the conversation.

        Args:
            conversation: The conversation to write, warnings, block and hourly limit included.

        Raises:
            DataPersistenceError: The database refused the write.
        """
        with transaction(self.session) as session:
            session.add(conversation)

    def list_static_faqs(self) -> list[StaticFaq]:
        """The static FAQs shown when the LLM is unavailable.

        Returns:
            Every `static_faq` row, by id.
        """
        return list(self.session.execute(select(StaticFaq).order_by(StaticFaq.id)).scalars())

    def get_source(self, content_id: int) -> SourceRow | None:
        """One content of the index with its document, as the citizen reads it under an answer.

        Args:
            content_id: The id of the content.

        Returns:
            The text, the summary, the headings and the document with its summary and its file;
            None when the index has no such content.
        """
        row = self.session.execute(
            select(
                KnowledgeBaseContent.id,
                KbNode.title,
                KbNode.description,
                KbSection.heading_path,
                KnowledgeBaseContent.text,
                KnowledgeBaseContent.summary,
                KbNode.file,
            )
            .join(KbNode, KbNode.id == KnowledgeBaseContent.document_id)
            .outerjoin(KbSection, KbSection.id == KnowledgeBaseContent.section_id)
            .where(KnowledgeBaseContent.id == content_id)
        ).first()
        if row is None:
            return None
        content, title, description, heading_path, text_, summary, file = row
        return SourceRow(
            content_id=content,
            document_title=title,
            document_summary=description,
            heading_path=list(heading_path) if heading_path is not None else [],
            text=text_,
            summary=summary,
            file=file,
        )

    def get_office_contacts(self) -> list[OfficeContact]:
        """The offices the citizen can be sent to.

        Returns:
            Every `office_contact` row, by id.
        """
        return list(
            self.session.execute(select(OfficeContact).order_by(OfficeContact.id)).scalars()
        )

    def find_conversation(self, owner_key: str) -> Conversation | None:
        """The conversation of `owner_key`, nothing being created or changed by the lookup.

        Args:
            owner_key: The key the conversation of the user is found again by.

        Returns:
            The conversation with that `owner_key`, None when the user has none yet.
        """
        return self.session.execute(
            select(Conversation).where(Conversation.owner_key == owner_key)
        ).scalar_one_or_none()

    def _cited_contents(
        self, session: Session | scoped_session, content_ids: Iterable[int]
    ) -> list[KnowledgeBaseContent]:
        """The contents an answer cites, read from the index by their ids.

        Args:
            session: The session of the transaction of `add_to_conversation`.
            content_ids: The ids the answer cites; the ones that are not there are skipped.

        Returns:
            The rows of `knowledge_base_content` with one of those ids, by id.
        """
        ids = list(content_ids)
        if not ids:
            return []
        return list(
            session.execute(
                select(KnowledgeBaseContent)
                .where(KnowledgeBaseContent.id.in_(ids))
                .order_by(KnowledgeBaseContent.id)
            ).scalars()
        )

    def _ordered_exchanges(
        self, session: Session | scoped_session, conversation: Conversation
    ) -> list[Question]:
        """The questions of the conversation, oldest first, by `asked_at` and then by `id`.

        Args:
            session: The session to read from.
            conversation: The conversation to read.

        Returns:
            Its questions, oldest first, each with its answer when it has one.
        """
        return list(
            session.execute(
                select(Question)
                .where(Question.conversation_id == conversation.id)
                .order_by(Question.asked_at, Question.id)
            ).scalars()
        )

    def _delete_exchanges(
        self, session: Session | scoped_session, exchanges: list[Question]
    ) -> None:
        """Delete the exchanges given, the answers and the citation rows with them.

        The contents the answers cite are the index and stay where they are: only the rows of
        `answer_content` that link them to these answers go away.

        Args:
            session: The session of the transaction.
            exchanges: The exchanges to delete, oldest first.
        """
        answers = [exchange.answer for exchange in exchanges]
        answer_ids = [answer.id for answer in answers if answer is not None]
        if answer_ids:
            session.execute(
                delete(answer_content).where(answer_content.c.answer_id.in_(answer_ids))
            )
        for answer in answers:
            if answer is not None:
                session.delete(answer)
        for exchange in exchanges:
            session.delete(exchange)

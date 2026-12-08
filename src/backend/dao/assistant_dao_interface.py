"""Persistence interface of the AI Assistant Management subsystem (GAI)."""

from __future__ import annotations

import datetime
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from models.answer import Answer
    from models.conversation import Conversation
    from models.index_build import IndexBuild
    from models.kb_node import KbNode
    from models.kb_section import KbSection
    from models.knowledge_base_content import KnowledgeBaseContent
    from models.office_contact import OfficeContact
    from models.question import Question
    from models.static_faq import StaticFaq


@dataclass(frozen=True)
class Hit:
    """One candidate of one search channel."""

    content_id: int
    document_id: uuid.UUID
    score: float
    channel: str


@dataclass(frozen=True)
class EvidenceRow:
    """What the retrieval needs of one retrieved chunk or window to build an evidence."""

    content_id: int
    document_id: uuid.UUID
    document_title: str  # kb_node.title of the document, whole
    heading_path: list[str]  # kb_section.heading_path, [] for a b0 window
    text: str
    embed_text: str
    span_start: int
    span_end: int
    file: str
    index_profile: str
    summary: str | None = None  # knowledge_base_content.summary, None for a b0 window


@dataclass(frozen=True)
class SourceRow:
    """One piece of evidence as the citizen reads it once it is listed under an answer."""

    content_id: int
    document_title: str  # kb_node.title of the document, whole
    document_summary: str  # kb_node.description of the document
    heading_path: list[str]  # kb_section.heading_path, [] for a b0 window
    text: str
    summary: str | None  # knowledge_base_content.summary, None for a b0 window
    file: str = ""  # kb_node.file, the document the text is checked against before it is shown


class AssistantDAOInterface(ABC):
    """Operations of `AssistantController` on its entities.

    Entities (SDD 3.2.2): `Conversation`, `Question`, `Answer`, `KnowledgeBaseContent`,
    `OfficeContact`, `StaticFaq`, and the pgvector search on the knowledge base. The features
    that need them add their methods here and in `AssistantDAO`.
    """

    @abstractmethod
    def replace_index(
        self,
        nodes: list[KbNode],
        sections: list[KbSection],
        contents: list[KnowledgeBaseContent],
        build: IndexBuild,
    ) -> None:
        """Write a whole build of the index of the knowledge base, as one transaction.

        The knowledge base is static: what the build hands over is the index from now on, and
        what the previous build wrote disappears. The rows of `index_build` are the only ones
        that stay, one per build.

        Args:
            nodes: Every node of the tree, the root, the sets and the documents.
            sections: Every section of the documents of `nodes`.
            contents: Every chunk of the index, with its embeddings.
            build: The row describing this build.

        Raises:
            DataPersistenceError: The database refused the writes, and the index written by
                the build before this one is still the one in force.
        """

    @abstractmethod
    def get_latest_index_build(self) -> IndexBuild | None:
        """Return the build of the index in force, the last one that was written.

        Returns:
            The row of `index_build` with the newest `created_at`, the one with the higher
            `id` when two were created in the same instant; None when no build was written.
        """

    @abstractmethod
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

    @abstractmethod
    def lexical_search(self, query: str, scope_path: str, k: int) -> list[Hit]:
        """The contents of the `structured` profile the words of `query` match.

        The words are searched in `OR`, one of them is enough; a query of only stopwords
        matches nothing.

        Args:
            query: The words to look for, already cleaned up.
            scope_path: The node of the tree the search is limited to, with its subtree.
            k: How many candidates to return, at most.

        Returns:
            The candidates best first by `ts_rank_cd`; the ties are broken by `id`.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """

    @abstractmethod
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

    @abstractmethod
    def route_by_description(
        self, vector: list[float], scope_path: str, n_documents: int = 5, n_sets: int = 3
    ) -> list[uuid.UUID]:
        """The documents the question is about, by the description vectors of the tree.

        The `n_documents` documents and the `n_sets` sets of the scope closest to `vector` by
        cosine distance on `description_embedding` are the route.

        Args:
            vector: The query vector, of the dimension of the index.
            scope_path: The node of the tree the search is limited to, with its subtree.
            n_documents: How many documents to take, at most.
            n_sets: How many sets to take, at most.

        Returns:
            The ids of the documents, without duplicates: the ones found directly, in the order
            they were found, then the children of the sets found, ordered by `path`.

        Raises:
            NotImplementedError: The database is not PostgreSQL with pgvector.
        """

    @abstractmethod
    def targeted_search(
        self, vector: list[float], document_ids: list[uuid.UUID], per_document: int = 20
    ) -> list[Hit]:
        """The best `structured` chunks of the given documents, `per_document` of each.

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

    @abstractmethod
    def load_evidence(self, content_ids: list[int]) -> list[EvidenceRow]:
        """What the retrieval needs to build an evidence for each content it kept.

        Args:
            content_ids: The ids of the contents, in the order the retrieval wants them.

        Returns:
            One row per id, in the same order; the ids that are not in the index are skipped.
        """

    @abstractmethod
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

    @abstractmethod
    def get_or_create_conversation(
        self,
        owner_key: str,
        screen: str,
        field: str | None,
        now: datetime.datetime,
    ) -> Conversation:
        """The conversation of `owner_key`, created with `started_at=now` when it is missing.

        `screen` and `source_field` are set to the ones given on every call: they are the
        context of the last opening. `started_at` is `now` only when the conversation is
        created, an existing one keeps the moment it started at.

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

    @abstractmethod
    def add_to_conversation(
        self,
        conversation: Conversation,
        question: Question,
        answer: Answer | None = None,
        content_ids: Iterable[int] = (),
        max_exchanges: int = 50,
    ) -> Question:
        """Add one exchange to the conversation, keeping only the last `max_exchanges`.

        The question goes in with its answer, when there is one; the `contents` of the answer
        become the citation rows of the `content_ids` that are in the index, the ones that are
        not there are dropped. Then the oldest exchanges over `max_exchanges` go away, by
        `asked_at` and then by `id`, their answers and their citation rows with them.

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

    @abstractmethod
    def list_exchanges(self, conversation: Conversation) -> list[Question]:
        """The exchanges of the conversation, oldest first.

        Args:
            conversation: The conversation to read.

        Returns:
            Its questions by `asked_at` and then by `id`, each with its answer when it has one.
        """

    @abstractmethod
    def clear_exchanges(self, conversation: Conversation) -> None:
        """Delete every question and answer of the conversation, citation rows included.

        The warnings, the block and the hourly limit of the conversation stay as they are:
        cleaning up the conversation does not reset them.

        Args:
            conversation: The conversation to clear.

        Raises:
            DataPersistenceError: The database refused the writes.
        """

    @abstractmethod
    def save_conversation_state(self, conversation: Conversation) -> None:
        """Commit what was changed on the conversation.

        Args:
            conversation: The conversation to write, warnings, block and hourly limit included.

        Raises:
            DataPersistenceError: The database refused the write.
        """

    @abstractmethod
    def list_static_faqs(self) -> list[StaticFaq]:
        """The static FAQs shown when the LLM is unavailable.

        Returns:
            Every `static_faq` row, by id.
        """

    @abstractmethod
    def get_source(self, content_id: int) -> SourceRow | None:
        """One content of the index with its document, as the citizen reads it under an answer.

        Args:
            content_id: The id of the content.

        Returns:
            The text, the summary, the headings and the document with its summary; None when the
            index has no such content.
        """

    @abstractmethod
    def get_office_contacts(self) -> list[OfficeContact]:
        """The offices the citizen can be sent to.

        Returns:
            Every `office_contact` row, by id.
        """

    @abstractmethod
    def find_conversation(self, owner_key: str) -> Conversation | None:
        """The conversation of `owner_key`, nothing being created or changed by the lookup.

        Args:
            owner_key: The key the conversation of the user is found again by.

        Returns:
            The conversation with that `owner_key`, None when the user has none yet.
        """

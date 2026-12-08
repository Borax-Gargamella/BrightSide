"""Fakes of the connectors the retrieval tests share: embedding and reranker.

- `FakeEmbeddingLlm` answers `embed` from a table of vectors (text -> vector), with a default
  vector for the texts the table does not have, and records every call.
- `FakeReranker` answers `rerank` from a table of scores (document text -> score), with a default
  score, and can be made unconfigured or failing.
- `SearchlessDao` is the base of the fake DAOs that never search the index.
- `FakeChatLlm` answers `complete_json` with replies prepared in order, and records every call.
- `FakeClock` is a clock and a timer the tests move by hand.
- `make_evidence` builds the evidence a retrieval would give.
"""

import datetime
import uuid
from collections.abc import Iterable

from dao.assistant_dao_interface import AssistantDAOInterface, EvidenceRow, Hit, SourceRow
from errors import ExternalServiceError
from external.llm_client_interface import LlmClientInterface
from external.reranker_client_interface import RerankerClientInterface
from models.answer import Answer
from models.conversation import Conversation
from models.knowledge_base_content import KnowledgeBaseContent
from models.office_contact import OfficeContact
from models.question import Question
from models.static_faq import StaticFaq
from services.assistant.content_retriever import Evidence

DIMENSIONS = 768
"""The dimension of the vectors the fake embedding gives."""

DEFAULT_VECTOR = [1.0 / DIMENSIONS**0.5] * DIMENSIONS
"""The vector of every text the table of `FakeEmbeddingLlm` does not have."""


class FakeEmbeddingLlm(LlmClientInterface):
    """The embedding connector of the tests.

    Args:
        vectors: The vector of each text, by text.
    """

    def __init__(self, vectors: dict[str, list[float]] | None = None) -> None:
        self.vectors = dict(vectors or {})
        self.calls: list[tuple[list[str], str, list[str] | None]] = []

    def complete(self, question: str, contents: list[str]) -> str:
        raise NotImplementedError

    def complete_json(
        self, system: str, user: str, *, schema: dict, max_tokens: int, model: str | None = None
    ) -> dict:
        raise NotImplementedError

    def embed(
        self, texts: list[str], *, role: str, titles: list[str] | None = None
    ) -> list[list[float]]:
        self.calls.append((list(texts), role, list(titles) if titles is not None else None))
        return [list(self.vectors.get(text, DEFAULT_VECTOR)) for text in texts]


class FakeReranker(RerankerClientInterface):
    """The reranker connector of the tests.

    Args:
        scores: The score of each document text, by text.
        default: The score of the texts the table does not have.
        configured: What `is_configured` answers.
        fail: Whether `rerank` raises `ExternalServiceError("reranker")`.
    """

    def __init__(
        self,
        scores: dict[str, float] | None = None,
        *,
        default: float = 0.0,
        configured: bool = True,
        fail: bool = False,
    ) -> None:
        self.scores = dict(scores or {})
        self.default = default
        self.configured = configured
        self.fail = fail
        self.calls: list[tuple[str, list[str], int | None]] = []

    def rerank(self, query: str, documents: list[str], top_n: int | None = None) -> list[float]:
        self.calls.append((query, list(documents), top_n))
        if self.fail:
            raise ExternalServiceError("reranker")
        return [self.scores.get(document, self.default) for document in documents]

    def is_configured(self) -> bool:
        return self.configured


class SearchlessDao(AssistantDAOInterface):
    """Base of the fake DAOs of the tests that never search the index.

    The search methods of the interface raise `NotImplementedError`: a fake that writes or reads
    the build only implements `replace_index` and `get_latest_index_build`. When the interface
    gets a new search method, it is added here and every such fake keeps working. The methods of
    the conversation, of the static FAQs and of the office contacts are here for the same reason.
    """

    def dense_search(self, vector: list[float], profile: str, scope_path: str, k: int) -> list[Hit]:
        raise NotImplementedError

    def lexical_search(self, query: str, scope_path: str, k: int) -> list[Hit]:
        raise NotImplementedError

    def summary_search(self, vector: list[float], scope_path: str, k: int) -> list[Hit]:
        raise NotImplementedError

    def route_by_description(
        self, vector: list[float], scope_path: str, n_documents: int = 5, n_sets: int = 3
    ) -> list[uuid.UUID]:
        raise NotImplementedError

    def targeted_search(
        self, vector: list[float], document_ids: list[uuid.UUID], per_document: int = 20
    ) -> list[Hit]:
        raise NotImplementedError

    def load_evidence(self, content_ids: list[int]) -> list[EvidenceRow]:
        raise NotImplementedError

    def search_contents(
        self, question_vector: list[float], scope_path: str, k: int
    ) -> list[KnowledgeBaseContent]:
        raise NotImplementedError

    def get_or_create_conversation(
        self,
        owner_key: str,
        screen: str,
        field: str | None,
        now: datetime.datetime,
    ) -> Conversation:
        raise NotImplementedError

    def add_to_conversation(
        self,
        conversation: Conversation,
        question: Question,
        answer: Answer | None = None,
        content_ids: Iterable[int] = (),
        max_exchanges: int = 50,
    ) -> Question:
        raise NotImplementedError

    def list_exchanges(self, conversation: Conversation) -> list[Question]:
        raise NotImplementedError

    def clear_exchanges(self, conversation: Conversation) -> None:
        raise NotImplementedError

    def save_conversation_state(self, conversation: Conversation) -> None:
        raise NotImplementedError

    def list_static_faqs(self) -> list[StaticFaq]:
        raise NotImplementedError

    def get_source(self, content_id: int) -> SourceRow | None:
        raise NotImplementedError

    def get_office_contacts(self) -> list[OfficeContact]:
        raise NotImplementedError

    def find_conversation(self, owner_key: str) -> Conversation | None:
        raise NotImplementedError


class FakeChatLlm(LlmClientInterface):
    """The chat connector of the tests: `complete_json` gives the prepared replies in order.

    A reply that is an exception is raised instead of returned. When the replies run out,
    `complete_json` raises `AssertionError`, so a test sees an unexpected call at once.

    Args:
        replies: The replies, in the order of the calls.
        clock: When given, every call moves it forward by `seconds_per_call`.
        seconds_per_call: How long each call takes on `clock`.
    """

    def __init__(
        self,
        replies: Iterable[dict | Exception] = (),
        *,
        clock: "FakeClock | None" = None,
        seconds_per_call: float = 0.0,
    ) -> None:
        self.replies = list(replies)
        self.clock = clock
        self.seconds_per_call = seconds_per_call
        self.calls: list[dict] = []

    def complete(self, question: str, contents: list[str]) -> str:
        raise NotImplementedError

    def complete_json(
        self, system: str, user: str, *, schema: dict, max_tokens: int, model: str | None = None
    ) -> dict:
        self.calls.append(
            {
                "system": system,
                "user": user,
                "schema": schema,
                "max_tokens": max_tokens,
                "model": model,
            }
        )
        if self.clock is not None:
            self.clock.advance(self.seconds_per_call)
        if not self.replies:
            raise AssertionError("unexpected call to complete_json")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def embed(
        self, texts: list[str], *, role: str, titles: list[str] | None = None
    ) -> list[list[float]]:
        raise NotImplementedError


class FakeClock:
    """A wall clock and a monotonic timer that only move when the test says so.

    Args:
        start: The time `now` gives first, timezone aware.
    """

    def __init__(self, start: datetime.datetime | None = None) -> None:
        self.current = start or datetime.datetime(2026, 12, 5, 10, 0, tzinfo=datetime.UTC)
        self.elapsed = 0.0

    def now(self) -> datetime.datetime:
        return self.current

    def timer(self) -> float:
        return self.elapsed

    def advance(self, seconds: float) -> None:
        self.current += datetime.timedelta(seconds=seconds)
        self.elapsed += seconds


def make_evidence(
    count: int,
    *,
    document_title: str = "Guida alle comunità energetiche",
    heading_path: list[str] | None = None,
    texts: list[str] | None = None,
) -> list[Evidence]:
    """Build the evidence a retrieval would give: labels `S1` onwards, ids 101 onwards.

    Args:
        count: How many pieces of evidence.
        document_title: The title of the document of every piece.
        heading_path: The headings of every piece; `["Capitolo 1", "Sezione <n>"]` when None.
        texts: The text of each piece; `"Testo della prova <n>."` when None.

    Returns:
        The evidence, `S1` first; the documents get the ids `uuid.UUID(int=<n>)`.
    """
    return [
        Evidence(
            label=f"S{n}",
            content_id=100 + n,
            document_id=uuid.UUID(int=n),
            document_title=document_title,
            heading_path=list(heading_path)
            if heading_path is not None
            else ["Capitolo 1", f"Sezione {n}"],
            text=texts[n - 1] if texts is not None else f"Testo della prova {n}.",
        )
        for n in range(1, count + 1)
    ]

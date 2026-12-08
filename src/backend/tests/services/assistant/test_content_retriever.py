r"""The query pipeline on a fake DAO: what every phase is asked, and what it hands back.

The DAO answers with the lists each test prepares and records the arguments of every call it gets,
so a test reads what the retrieval asked and with what; the embedding and the reranker are the
shared fakes, and the knowledge base folder is `tmp_path`. Every row the fake DAO builds is of the
`structured` profile and is cut from `doc.md`, the document `make` writes there with the text of
every row; the tests that want a text left out give it a document that is not there, or a text the
document does not hold.
"""

import json
import logging
import uuid
from collections.abc import Iterable
from pathlib import Path

import pytest

from dao.assistant_dao_interface import EvidenceRow, Hit
from errors import ExternalServiceError
from models.index_build import IndexBuild
from services.assistant.content_retriever import ContentRetriever
from tests.services.assistant.fakes import FakeEmbeddingLlm, FakeReranker, SearchlessDao

QUESTION = "Quanti pannelli posso mettere sul tetto di Marco Bianchi?"
"""The question of the citizen, with the personal data that must not reach the log."""

PERSONAL_DATA = ("Marco", "Bianchi")
"""What the record must not hold, the length of the question only being kept of it."""

DOC_MD = "\n\n".join(f"text {number}" for number in range(1, 300))
"""The document every default row is cut from, with the text of each of them."""

SCREEN = "Impianto"
"""The screen the question was asked from, one of the two the context text is built on."""

FIELD = "Comune"
"""The field of that screen, the other of the two the context text is built on."""

PREVIOUS_TURN = "Serve una pratica per il tetto?"
"""What the citizen asked before, the text of the previous turn channel being built on it."""

CONTEXT_TEXT = f"{QUESTION}\nSchermata: {SCREEN} · campo: {FIELD}"
"""The text the retriever embeds for the context channel."""

PREVIOUS_TEXT = f"{PREVIOUS_TURN}\n{QUESTION}"
"""The text the retriever embeds for the previous turn channel."""

TEXTS = {"question": QUESTION, "context": CONTEXT_TEXT, "previous": PREVIOUS_TEXT}
"""The text of each channel the retriever may ask a vector for, by the name the tests use."""

VECTORS = {"question": [1.0, 0.0], "context": [0.0, 1.0], "previous": [0.0, 0.0]}
"""The vector the fake embedding gives each of those texts, so every channel gets its own."""

EMBEDDINGS = {TEXTS[name]: VECTORS[name] for name in VECTORS}
"""The table the fake embedding answers from, the question having a vector of its own too."""

LOGGER_NAME = "services.assistant.content_retriever"
"""The logger the retriever writes the record of the retrieval to."""

PHASES = {"embed", "search", "fusion", "load", "rerank", "expand"}
"""The phases every retrieval times, whatever it finds on the way."""

DOCUMENTS: dict[int, uuid.UUID] = {}
"""The document each `content_id` of the tests belongs to, the same one wherever it is found."""


def document(content_id: int) -> uuid.UUID:
    """The document of `content_id`, made once and kept for the whole run."""
    return DOCUMENTS.setdefault(content_id, uuid.uuid4())


def hits(channel: str, *content_ids: int) -> list[Hit]:
    """The candidates of one channel, in the order the channel ranks them."""
    return [Hit(content_id, document(content_id), 1.0, channel) for content_id in content_ids]


def scores(by_id: dict[int, float]) -> dict[str, float]:
    """The scores of the reranker, given by content id and written as the fake wants them."""
    return {f"text {content_id}": score for content_id, score in by_id.items()}


class RecordingDao(SearchlessDao):
    """The DAO of the tests: the answers each test prepares, and the calls it got.

    Every search answers with what was prepared for it and records the arguments it was given. The
    dense one answers by the vector it is asked with, the vector of each text being the one the
    fake embedding hands out (`VECTORS`), so the keys of `dense` are the names of those texts.
    `load_evidence` builds a row for every id it is given, its text and its embedded text being
    `text <id>`, unless the test prepared a row of its own for it. The build of the index is not its
    business, the two methods that write and read it raising.

    Args:
        dense: The candidates of each dense search, by the name of the text it is asked with.
        lexical: The candidates of the lexical search.
        summary: The candidates of the summary search.
        targeted: The candidates of the targeted search.
        routed: The documents `route_by_description` answers with.
        rows: The rows of `load_evidence` by content id, the others being made up.
    """

    def __init__(
        self,
        dense: dict[str, list[Hit]] | None = None,
        lexical: Iterable[Hit] = (),
        summary: Iterable[Hit] = (),
        targeted: Iterable[Hit] = (),
        routed: Iterable[uuid.UUID] = (),
        rows: dict[int, EvidenceRow] | None = None,
    ) -> None:
        self.dense = {tuple(VECTORS[name]): list(found) for name, found in (dense or {}).items()}
        self.lexical = list(lexical)
        self.summary = list(summary)
        self.targeted = list(targeted)
        self.routed = list(routed)
        self.rows = dict(rows or {})
        self.calls: list[tuple] = []

    def replace_index(self, nodes, sections, contents, build: IndexBuild) -> None:
        raise NotImplementedError

    def get_latest_index_build(self) -> IndexBuild | None:
        raise NotImplementedError

    def dense_search(self, vector: list[float], profile: str, scope_path: str, k: int) -> list[Hit]:
        self.calls.append(("dense_search", tuple(vector), profile, scope_path, k))
        return list(self.dense.get(tuple(vector), []))

    def lexical_search(self, query: str, scope_path: str, k: int) -> list[Hit]:
        self.calls.append(("lexical_search", query, scope_path, k))
        return list(self.lexical)

    def summary_search(self, vector: list[float], scope_path: str, k: int) -> list[Hit]:
        self.calls.append(("summary_search", tuple(vector), scope_path, k))
        return list(self.summary)

    def route_by_description(
        self, vector: list[float], scope_path: str, n_documents: int = 5, n_sets: int = 3
    ) -> list[uuid.UUID]:
        self.calls.append(("route_by_description", tuple(vector), scope_path, n_documents, n_sets))
        return list(self.routed)

    def targeted_search(
        self, vector: list[float], document_ids: list[uuid.UUID], per_document: int = 20
    ) -> list[Hit]:
        self.calls.append(("targeted_search", tuple(vector), tuple(document_ids), per_document))
        return list(self.targeted)

    def load_evidence(self, content_ids: list[int]) -> list[EvidenceRow]:
        self.calls.append(("load_evidence", list(content_ids)))
        return [self._row(content_id) for content_id in content_ids]

    def _row(self, content_id: int) -> EvidenceRow:
        if content_id in self.rows:
            return self.rows[content_id]
        return EvidenceRow(
            content_id=content_id,
            document_id=document(content_id),
            document_title=f"Document {content_id}",
            heading_path=["Topic"],
            text=f"text {content_id}",
            embed_text=f"text {content_id}",
            span_start=0,
            span_end=len(f"text {content_id}"),
            file="doc.md",
            index_profile="structured",
        )


class NamedReranker(FakeReranker):
    """The reranker of the tests, with the name the real connector would have of itself."""

    name = "bge-reranker-v2-m3"


@pytest.fixture
def llm() -> FakeEmbeddingLlm:
    """The embedding connector, answering from the table of the tests."""
    return FakeEmbeddingLlm(EMBEDDINGS)


@pytest.fixture
def make(tmp_path: Path):
    """A retriever reading the documents of `tmp_path`, built by the test with its own fakes."""

    (tmp_path / "doc.md").write_text(DOC_MD, encoding="utf-8")

    def build(
        dao: SearchlessDao, llm: FakeEmbeddingLlm, reranker: FakeReranker, **kwargs
    ) -> ContentRetriever:
        return ContentRetriever(dao, llm, reranker, kb_dir=tmp_path, **kwargs)

    return build


def test_retrieve_always_sends_original_question_to_primary_and_reranker(make, llm):
    dao = RecordingDao(
        dense={
            "question": hits("primary", 1),
            "context": hits("context", 2),
            "previous": hits("previous", 3),
        }
    )
    reranker = FakeReranker(scores({1: 0.9, 2: 0.8, 3: 0.7}))

    result = make(dao, llm, reranker).retrieve(QUESTION, SCREEN, FIELD, PREVIOUS_TURN)

    assert llm.calls == [([QUESTION, CONTEXT_TEXT, PREVIOUS_TEXT], "query", None)]
    assert dao.calls[0] == ("dense_search", tuple(VECTORS["question"]), "structured", "root", 128)
    assert reranker.calls == [(QUESTION, ["text 1", "text 2", "text 3"], None)]
    assert [item.content_id for item in result.evidence] == [1, 2, 3]


def test_retrieve_embeds_once(make, llm):
    dao = RecordingDao(dense={"question": hits("primary", 1)})

    make(dao, llm, FakeReranker()).retrieve(QUESTION, SCREEN, FIELD, PREVIOUS_TURN)

    assert len(llm.calls) == 1
    assert len(llm.calls[0][0]) == 3


def test_retrieve_returns_15_labelled_evidence(make, llm):
    ids = list(range(1, 41))
    dao = RecordingDao(dense={"question": hits("primary", *ids)})
    reranker = FakeReranker({f"text {content_id}": content_id / 100 for content_id in ids})

    result = make(dao, llm, reranker).retrieve(QUESTION, None, None)

    assert [item.label for item in result.evidence] == [f"S{number}" for number in range(1, 16)]
    assert [item.content_id for item in result.evidence] == list(range(40, 25, -1))
    assert [item.text for item in result.evidence] == [f"text {n}" for n in range(40, 25, -1)]
    assert [item.document_id for item in result.evidence] == [
        document(content_id) for content_id in range(40, 25, -1)
    ]
    assert result.degraded is False
    assert result.log.reranked[0] == (40, pytest.approx(0.40))
    assert result.log.evidence == list(range(40, 25, -1))


def test_retrieve_below_threshold_returns_empty(make, llm):
    dao = RecordingDao(dense={"question": hits("primary", 1, 2)})
    reranker = FakeReranker(scores({1: 0.4, 2: 0.3}))

    result = make(dao, llm, reranker, threshold=0.5).retrieve(QUESTION, None, None)

    assert result.evidence == []
    assert result.log.best_score == pytest.approx(0.4)
    assert result.log.threshold == 0.5
    assert result.log.evidence == []
    assert result.degraded is False


def test_tc_ai_1_7_no_relevant_content(make, llm):
    dao = RecordingDao()
    reranker = FakeReranker()

    result = make(dao, llm, reranker).retrieve(QUESTION, None, None)

    assert result.evidence == []
    assert reranker.calls == []
    assert result.log.fused == []
    assert result.log.best_score is None
    assert result.log.threshold is None
    assert result.degraded is False


def test_retrieve_without_reranker_is_degraded(make, llm):
    dao = RecordingDao(
        dense={"question": hits("primary", 7, 3)},
        summary=hits("summary", 9),
    )
    reranker = FakeReranker(configured=False)

    result = make(dao, llm, reranker, threshold=0.5).retrieve(QUESTION, None, None)

    assert reranker.calls == []
    assert result.degraded is True
    assert [item.content_id for item in result.evidence] == [7, 3, 9]
    assert [item.label for item in result.evidence] == ["S1", "S2", "S3"]
    assert result.log.reranked == []
    assert result.log.best_score is None
    assert result.log.threshold is None


def test_retrieve_reranker_failure_raises_external_service_error(make, llm):
    dao = RecordingDao(dense={"question": hits("primary", 1)})
    reranker = FakeReranker(fail=True)

    with pytest.raises(ExternalServiceError):
        make(dao, llm, reranker).retrieve(QUESTION, None, None)

    assert len(reranker.calls) == 1


def test_retrieve_context_channels_only_add_candidates(make, llm):
    primary = list(range(1, 129))
    dao = RecordingDao(
        dense={
            "question": hits("primary", *primary),
            "context": hits("context", 200, 201),
            "previous": hits("previous", 300),
        }
    )

    result = make(dao, llm, FakeReranker(configured=False)).retrieve(
        QUESTION, SCREEN, FIELD, PREVIOUS_TURN
    )

    assert result.log.fused[: len(primary)] == primary
    assert result.log.fused[len(primary) :] == [200, 300, 201]
    assert ("dense_search", tuple(VECTORS["context"]), "structured", "root", 32) in dao.calls
    assert ("dense_search", tuple(VECTORS["previous"]), "structured", "root", 32) in dao.calls


def test_retrieve_b0_profile_uses_only_windows(make, llm):
    dao = RecordingDao(dense={"question": hits("primary", 1, 2)}, lexical=hits("lexical", 9))
    reranker = FakeReranker(scores({2: 0.9, 1: 0.8}))

    result = make(dao, llm, reranker, profile="b0").retrieve(QUESTION, SCREEN, FIELD, PREVIOUS_TURN)

    assert llm.calls == [([QUESTION], "query", None)]
    assert dao.calls == [
        ("dense_search", tuple(VECTORS["question"]), "b0", "root", 128),
        ("load_evidence", [1, 2]),
    ]
    assert [item.content_id for item in result.evidence] == [2, 1]


def test_retrieve_respects_channels(make, llm):
    dao = RecordingDao(dense={"question": hits("primary", 1)}, lexical=hits("lexical", 2))

    make(dao, llm, FakeReranker(), channels=["lexical"]).retrieve(
        QUESTION, SCREEN, FIELD, PREVIOUS_TURN
    )

    names = [call[0] for call in dao.calls]
    assert names.count("dense_search") == 1
    assert "lexical_search" in names
    assert "summary_search" not in names
    assert "route_by_description" not in names
    assert "targeted_search" not in names
    assert llm.calls == [([QUESTION], "query", None)]


def test_retrieve_strips_title_emphasis(make, llm):
    row = EvidenceRow(
        content_id=7,
        document_id=document(7),
        document_title="**Titolo** con __enfasi__",
        heading_path=["Sotto"],
        text="text 7",
        embed_text="text 7",
        span_start=0,
        span_end=6,
        file="doc.md",
        index_profile="structured",
    )
    dao = RecordingDao(dense={"question": hits("primary", 7)}, rows={7: row})

    result = make(dao, llm, FakeReranker(scores({7: 0.9}))).retrieve(QUESTION, None, None)

    assert [item.document_title for item in result.evidence] == ["Titolo con enfasi"]
    assert [item.heading_path for item in result.evidence] == [["Sotto"]]


def test_retrieve_leaves_out_the_evidence_that_drifted(make, llm):
    row = EvidenceRow(
        content_id=7,
        document_id=document(7),
        document_title="Document 7",
        heading_path=[],
        text="what the index stored",
        embed_text="text 7",
        span_start=0,
        span_end=21,
        file="absent.md",
        index_profile="b0",
    )
    dao = RecordingDao(dense={"question": hits("primary", 7)}, rows={7: row})

    result = make(dao, llm, FakeReranker(scores({7: 0.9}))).retrieve(QUESTION, None, None)

    assert result.evidence == []
    assert result.log.expanded_drifted == 1


def test_retrieve_leaves_out_a_chunk_its_document_does_not_hold(make, llm):
    changed = EvidenceRow(
        content_id=5,
        document_id=document(5),
        document_title="Document 5",
        heading_path=["Topic"],
        text="text 5 with words the document never wrote",
        embed_text="text 5",
        span_start=0,
        span_end=6,
        file="doc.md",
        index_profile="structured",
    )
    dao = RecordingDao(dense={"question": hits("primary", 4, 5, 6)}, rows={5: changed})
    reranker = FakeReranker(scores({4: 0.9, 5: 0.8, 6: 0.7}))

    result = make(dao, llm, reranker).retrieve(QUESTION, None, None)

    assert [(item.label, item.content_id) for item in result.evidence] == [("S1", 4), ("S2", 6)]
    assert result.log.expanded_drifted == 1


def test_unknown_profile_or_channel_raises(tmp_path):
    with pytest.raises(ValueError, match="profile"):
        ContentRetriever(RecordingDao(), FakeEmbeddingLlm(), FakeReranker(), profile="wide")
    with pytest.raises(ValueError, match="channels"):
        ContentRetriever(
            RecordingDao(),
            FakeEmbeddingLlm(),
            FakeReranker(),
            channels=["lexical", "dense"],
            kb_dir=tmp_path,
        )


def test_log_has_phases_and_no_question_text(make, llm, caplog):
    dao = RecordingDao(
        dense={
            "question": hits("primary", 1),
            "context": hits("context", 2),
            "previous": hits("previous", 3),
        }
    )

    with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
        result = make(dao, llm, NamedReranker(scores({1: 0.9}))).retrieve(
            QUESTION, SCREEN, FIELD, PREVIOUS_TURN
        )

    assert set(result.log.latencies_ms) == PHASES
    assert result.log.question_length == len(QUESTION)
    assert result.log.models == {"reranker": "bge-reranker-v2-m3"}
    record = json.dumps(result.log.to_record(), sort_keys=True)
    for marker in PERSONAL_DATA:
        assert marker not in record
        assert marker not in caplog.text

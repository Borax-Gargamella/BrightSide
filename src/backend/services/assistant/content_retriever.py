r"""Retrieve the knowledge base evidence an answer is built on (Spec, query pipeline).

One retrieval asks the embedding model once and searches the index with what it gets back: the
question alone feeds the primary channel and the reranker, while the screen and the field the
question was asked from and the turn before it feed channels that only ever add candidates to those
of the primary one, the channels being fused by `fuse`. What the fusion keeps is loaded from the
index, reranked on the original question and widened to the whole blocks it touches, and the best
`k_final` pieces become the evidence, labelled `S1` onwards. A piece whose text is not the one of
its document of the knowledge base is left out: what the model reads and the citizen is shown is
never anything but the knowledge base as it is written.

The `structured` profile runs every channel; the `b0` one runs the primary channel only, the one
of the fixed windows, and it is the baseline the other is measured against. The evidence comes back
empty when the best score of the reranker falls below the threshold, and an answer is degraded when
the reranker has no service to call, the order of the fusion then being the order of the evidence.

Nothing of the question goes into the log the retrieval leaves behind, identifiers and numbers only
(`RNF_LE_5`); the screen and the field and the previous turn are embedded, never written down.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from dao.assistant_dao_interface import AssistantDAOInterface, EvidenceRow, Hit
from external.llm_client_interface import LlmClientInterface
from external.reranker_client_interface import RerankerClientInterface
from services.assistant.kb.expansion import B0, BlockExpander
from services.assistant.kb.fusion import fuse
from services.assistant.kb.summaries import STRUCTURED
from services.assistant.retrieval_log import RetrievalLog

logger = logging.getLogger(__name__)

KB_DIR = Path(__file__).resolve().parents[3] / "knowledge_base" / "kb"
"""The folder of the knowledge base documents, where the expander reads the blocks from."""

PRIMARY_K = 128
"""How many candidates the primary channel keeps, the guarantee the other channels add to."""

LEXICAL_K = 100
"""How many candidates the lexical channel keeps."""

SUMMARY_K = 50
"""How many candidates the summary channel keeps."""

ROUTED_DOCUMENTS = 5
"""How many documents the routing of the targeted channel keeps."""

ROUTED_SETS = 3
"""How many sets the routing of the targeted channel keeps, their documents being searched too."""

TARGETED_PER_DOCUMENT = 20
"""How many chunks of each routed document the targeted channel keeps."""

CONTEXT_K = 32
"""How many candidates the channel of the screen and the field keeps."""

PREVIOUS_K = 32
"""How many candidates the channel of the previous turn keeps."""

K_FINAL = 15
"""How many pieces of evidence the answer is built on, `S1` to `S15`."""

CHANNELS = ("lexical", "summary", "targeted", "context", "previous")
"""The channels besides the primary one, in the order the fusion is given them."""

PRIMARY = "primary"
"""The name the primary channel is written under in the log; it is never a channel of `CHANNELS`."""


@dataclass(frozen=True)
class Evidence:
    """One piece of evidence the answer is built on, with the label it is cited by.

    Args:
        label: The label the answer cites the evidence by, `S1` onwards.
        content_id: The row of the index the evidence was cut from.
        document_id: The document node the content belongs to.
        document_title: The title of that document, without the Markdown emphasis.
        heading_path: The headings the content sits under, the outermost first.
        text: The text of the evidence, widened to the whole blocks it touches.
        summary: The summary of the chunk, the one listed with the sources of the answer; None
            when the content has none.
    """

    label: str
    content_id: int
    document_id: uuid.UUID
    document_title: str
    heading_path: list[str]
    text: str
    summary: str | None = None


@dataclass
class RetrievalResult:
    """What one retrieval hands over: the evidence, whether it is degraded, and its log.

    Args:
        evidence: The evidence to hand to the model, best first; empty below the threshold.
        degraded: True when the reranker has no service and the fusion order stands alone.
        log: The diagnostic record of the retrieval, identifiers and numbers only.
    """

    evidence: list[Evidence]
    degraded: bool
    log: RetrievalLog


def _plain_title(title: str) -> str:
    """The title of a document as the answer cites it, without the Markdown emphasis.

    Args:
        title: The title as the node of the tree stores it.

    Returns:
        str: The title with `**` and `__` taken out.
    """
    return title.replace("**", "").replace("__", "")


class ContentRetriever:
    """The query pipeline: search the index, fuse, rerank, expand, label the evidence.

    The retriever is built once and asked many questions: the expander it holds keeps the documents
    it has read, so a document is split into blocks once per retriever.

    Args:
        dao: The data access of the assistant, which answers the searches and the evidence.
        llm: The embedding connector, asked once per retrieval for the vectors of the question.
        reranker: The reranker connector; when it has no service the fusion order stands.
        profile: The index profile to search, `structured` or `b0`.
        threshold: The best score an answer needs; below it the evidence comes back empty.
        kb_dir: The folder of the knowledge base the documents are read from.
        k_final: How many pieces of evidence the answer is built on.
        channels: The channels besides the primary one; None takes all of `CHANNELS`.
        scope_path: The node of the tree the searches are limited to, with its subtree.

    Raises:
        ValueError: The profile is not one of the two, or a channel is not one of `CHANNELS`.
    """

    def __init__(
        self,
        dao: AssistantDAOInterface,
        llm: LlmClientInterface,
        reranker: RerankerClientInterface,
        *,
        profile: str = STRUCTURED,
        threshold: float = 0.0,
        kb_dir: Path = KB_DIR,
        k_final: int = K_FINAL,
        channels: Iterable[str] | None = None,
        scope_path: str = "root",
    ) -> None:
        if profile not in (STRUCTURED, B0):
            raise ValueError(f"unknown profile {profile!r}, expected {STRUCTURED!r} or {B0!r}")
        chosen = tuple(CHANNELS) if channels is None else tuple(channels)
        unknown = sorted(set(chosen) - set(CHANNELS))
        if unknown:
            raise ValueError(f"unknown channels: {', '.join(unknown)}")
        self._dao = dao
        self._llm = llm
        self._reranker = reranker
        self._profile = profile
        self._threshold = threshold
        self._k_final = k_final
        self._channels = tuple(name for name in CHANNELS if name in chosen)
        self._scope_path = scope_path
        self._expander = BlockExpander(kb_dir)

    def retrieve(
        self,
        question: str,
        screen: str | None,
        field: str | None,
        previous_turn: str | None = None,
    ) -> RetrievalResult:
        """Run the pipeline on `question` and hand over the evidence it leaves behind.

        Args:
            question: The question of the citizen, the text the primary channel and the reranker
                always work on.
            screen: The screen the question was asked from, None when there is none.
            field: The field of that screen the question was asked from, None when there is none.
            previous_turn: What the citizen asked before, None when the question stands alone.

        Returns:
            RetrievalResult: The evidence labelled `S1` onwards, empty when the best score of the
                reranker falls below the threshold; whether the answer is degraded; the log.

        Raises:
            ExternalServiceError: The reranker has a service and it failed.
        """
        log = RetrievalLog.start(self._profile, question)
        with log.phase("embed"):
            vectors = self._vectors(question, screen, field, previous_turn)
        with log.phase("search"):
            primary, others = self._search(question, vectors, log)
        with log.phase("fusion"):
            fused = fuse(primary, others)
            log.fused = [hit.content_id for hit in fused]
        with log.phase("load"):
            rows = {row.content_id: row for row in self._dao.load_evidence(log.fused)}
        with log.phase("rerank"):
            chosen_rows = self._rerank(question, fused, rows, log)
        with log.phase("expand"):
            evidence = self._expand(chosen_rows, log)
        log.evidence = [item.content_id for item in evidence]
        self._record_models(log)
        log.emit(logger)
        return RetrievalResult(evidence=evidence, degraded=log.degraded, log=log)

    def _vectors(
        self, question: str, screen: str | None, field: str | None, previous_turn: str | None
    ) -> dict[str, list[float]]:
        """The vectors of the search, asked to the embedding model in one call.

        The question is the first text and feeds the primary channel; the screen with the field and
        the turn before add a text of their own, and only when their channel is on. The `b0` profile
        asks for the question alone.

        Args:
            question: The question of the citizen.
            screen: The screen the question was asked from, None when there is none.
            field: The field of that screen, None when there is none.
            previous_turn: What the citizen asked before, None when the question stands alone.

        Returns:
            dict[str, list[float]]: The vector of every text asked, the question's under `question`
                and the others under the name of the channel they belong to.
        """
        texts = [question]
        asked: list[str] = []
        if self._profile == STRUCTURED:
            if "context" in self._channels and (screen or field):
                texts.append(f"{question}\nSchermata: {screen or '-'} · campo: {field or '-'}")
                asked.append("context")
            if "previous" in self._channels and previous_turn:
                texts.append(f"{previous_turn}\n{question}")
                asked.append("previous")
        vectors = self._llm.embed(texts, role="query")
        return dict(zip(("question", *asked), vectors, strict=True))

    def _search(
        self, question: str, vectors: dict[str, list[float]], log: RetrievalLog
    ) -> tuple[list[Hit], dict[str, list[Hit]]]:
        """Ask every channel that is on, and write down what each one answered.

        Args:
            question: The question, the text the lexical channel searches on.
            vectors: The vectors of `_vectors`, the question's under `question`.
            log: The record the candidates of every channel are written into.

        Returns:
            tuple[list[Hit], dict[str, list[Hit]]]: The candidates of the primary channel as it
                gave them, and those of the other channels by channel name, in the order of
                `CHANNELS`. A channel that is off, or has no text of its own to search with, is
                asked nothing and is left out of the record.
        """
        scope = self._scope_path
        vector = vectors["question"]
        if self._profile == B0:
            primary = self._dao.dense_search(vector, B0, scope, PRIMARY_K)
            log.add_channel(PRIMARY, primary)
            return primary, {}

        primary = self._dao.dense_search(vector, STRUCTURED, scope, PRIMARY_K)
        others: dict[str, list[Hit]] = {}
        if "lexical" in self._channels:
            others["lexical"] = self._dao.lexical_search(question, scope, LEXICAL_K)
        if "summary" in self._channels:
            others["summary"] = self._dao.summary_search(vector, scope, SUMMARY_K)
        if "targeted" in self._channels:
            documents = self._dao.route_by_description(vector, scope, ROUTED_DOCUMENTS, ROUTED_SETS)
            others["targeted"] = self._dao.targeted_search(vector, documents, TARGETED_PER_DOCUMENT)
        if "context" in vectors:
            others["context"] = self._dao.dense_search(
                vectors["context"], STRUCTURED, scope, CONTEXT_K
            )
        if "previous" in vectors:
            others["previous"] = self._dao.dense_search(
                vectors["previous"], STRUCTURED, scope, PREVIOUS_K
            )
        for name, hits in ((PRIMARY, primary), *others.items()):
            log.add_channel(name, hits)
        return primary, others

    def _rerank(
        self, question: str, fused: list[Hit], rows: dict[int, EvidenceRow], log: RetrievalLog
    ) -> list[EvidenceRow]:
        """The rows the answer is built on, in the order the answer reads them.

        The reranker is given the original question and the text that was indexed for every
        candidate, never the text of the screen or of the previous turn. The scores order the
        candidates, the fusion order breaking the ties.

        Args:
            question: The original question, the only text the reranker is given.
            fused: The candidates the fusion kept, in its order; the ones with no row are skipped.
            rows: The rows of the candidates, by content id.
            log: The record the scores, the threshold and the degraded flag go into.

        Returns:
            list[EvidenceRow]: The best `k_final` rows, best first, empty when the best score is
                below the threshold; without a reranker it is the fusion order itself, and nothing
                is scored.

        Raises:
            ExternalServiceError: The reranker has a service and it failed.
        """
        ordered = [rows[hit.content_id] for hit in fused if hit.content_id in rows]
        if not self._reranker.is_configured():
            log.degraded = True
            return ordered[: self._k_final]
        if not ordered:
            return []

        scores = self._reranker.rerank(question, [row.embed_text for row in ordered])
        order = sorted(range(len(ordered)), key=lambda index: (-scores[index], index))
        ranked = [(ordered[index], scores[index]) for index in order]
        log.reranked = [(row.content_id, score) for row, score in ranked]
        log.threshold = self._threshold
        log.best_score = ranked[0][1]
        if log.best_score < self._threshold:
            return []
        return [row for row, _ in ranked[: self._k_final]]

    def _expand(self, rows: list[EvidenceRow], log: RetrievalLog) -> list[Evidence]:
        """The evidence of the answer, every row widened to the whole blocks it touches.

        Args:
            rows: The rows the reranker left, best first.
            log: The record the rows left out, their text not being the one of the file, are
                counted into.

        Returns:
            list[Evidence]: The evidence, labelled `S1` onwards in the order of `rows`, without
                the rows whose text is not faithful to their document.
        """
        evidence = []
        for row in rows:
            expanded = self._expander.expand(
                row.file, row.index_profile, row.span_start, row.span_end, row.text
            )
            if expanded.drifted:
                log.expanded_drifted += 1
                continue
            evidence.append(
                Evidence(
                    label=f"S{len(evidence) + 1}",
                    content_id=row.content_id,
                    document_id=row.document_id,
                    document_title=_plain_title(row.document_title),
                    heading_path=row.heading_path,
                    text=expanded.text,
                    summary=row.summary,
                )
            )
        return evidence

    def is_faithful(self, file: str, text: str) -> bool:
        """Whether `text` is written in the document `file` of the knowledge base as it is.

        Args:
            file: The name of the document the text was cut from.
            text: The text about to be shown.

        Returns:
            bool: True when its words, white space aside, stand in that order in the document.
        """
        return self._expander.is_faithful(file, text)

    def _record_models(self, log: RetrievalLog) -> None:
        """Write into `log` the models that answered, the ones that have a name to write.

        Args:
            log: The record of this retrieval.
        """
        name = getattr(self._reranker, "name", None)
        if name:
            log.models = {"reranker": name}

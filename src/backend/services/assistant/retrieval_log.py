"""The diagnostic record one retrieval leaves in the log.

Every retrieval writes one record of what it did: which candidates each channel gave and with what
score, the order the fusion left them in, the scores of the reranker, the evidences given to the
model, how long each phase took and which models answered. It is what the evaluation of M6 reads
and what a single wrong answer is debugged with.

The record holds identifiers, numbers and the names of channels, phases and models, and nothing
else: never the text of the question, of the context or of the previous turn, which may hold
personal data (RNF_LE_5). `start` is the only place a text comes in, and it keeps its length.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from dao.assistant_dao_interface import Hit

SCORE_DECIMALS = 6
"""The decimals the scores of the record keep."""

LATENCY_DECIMALS = 1
"""The decimals the duration of a phase keeps, in milliseconds."""

LOG_MESSAGE = "retrieval %s"
"""The line the record is written with: the word `retrieval` and the record as JSON."""


@dataclass
class RetrievalLog:
    """What one retrieval writes down about itself, identifiers and numbers only.

    The retrieval fills the fields as it goes: `add_channel` for every channel it asked, `phase`
    around every phase it times, and the fields of the fusion, of the reranking and of the chosen
    evidences as it reaches them. `to_record` gives the record as plain data and `emit` writes it
    as one line of the log.

    Attributes:
        profile: The index profile the retrieval ran with.
        question_length: How long the question was, the only thing kept of it.
        channels: The candidates of each channel, by channel name, as (content_id, score) pairs in
            the order the channel gave them.
        fused: The content ids left by the fusion, in its order.
        reranked: The content ids with the score of the reranker, as (content_id, score) pairs,
            best first.
        evidence: The content ids given to the model, S1 first.
        threshold: The threshold the answer was compared with, None when there was none.
        best_score: The best score of the retrieval, None when nothing was scored.
        degraded: Whether the retrieval gave a degraded answer, the reranker not having answered.
        expanded_drifted: How many evidences were left out, their text not being the file's.
        latencies_ms: How long each phase took, in milliseconds, by phase name.
        models: The model that answered for each role, by role name.
    """

    profile: str
    question_length: int = 0
    channels: dict[str, list[tuple[int, float]]] = field(default_factory=dict)
    fused: list[int] = field(default_factory=list)
    reranked: list[tuple[int, float]] = field(default_factory=list)
    evidence: list[int] = field(default_factory=list)
    threshold: float | None = None
    best_score: float | None = None
    degraded: bool = False
    expanded_drifted: int = 0
    latencies_ms: dict[str, float] = field(default_factory=dict)
    models: dict[str, str] = field(default_factory=dict)

    @classmethod
    def start(cls, profile: str, question: str) -> RetrievalLog:
        """The empty log of one retrieval, the only place where the question is seen.

        Args:
            profile: The index profile the retrieval runs with.
            question: The question as the citizen wrote it, of which only the length is kept.

        Returns:
            RetrievalLog: The log with the profile and the length of the question, everything else
                still empty.
        """
        return cls(profile=profile, question_length=len(question))

    def add_channel(self, name: str, hits: list[Hit]) -> None:
        """Write down the candidates one channel gave, in the order it gave them.

        Args:
            name: The name of the channel, one of the names the retrieval uses.
            hits: The candidates of that channel, best first.
        """
        self.channels[name] = [
            (hit.content_id, round(float(hit.score), SCORE_DECIMALS)) for hit in hits
        ]

    @contextmanager
    def phase(self, name: str) -> Iterator[None]:
        """Time a phase of the retrieval, adding its time to the times of the same phase.

        The time is taken when the block ends, also when the block ends with an exception: the
        phase that failed is exactly the one worth reading in the log.

        Args:
            name: The name of the phase, one of the names the retrieval uses.

        Yields:
            None, once the block is over.
        """
        started = time.perf_counter()
        try:
            yield
        finally:
            elapsed = (time.perf_counter() - started) * 1000.0
            self.latencies_ms[name] = round(
                self.latencies_ms.get(name, 0.0) + elapsed, LATENCY_DECIMALS
            )

    def to_record(self) -> dict:
        """The whole record as plain data, ready to be serialised as JSON.

        Returns:
            dict: Every field of the log, with the pairs written as lists and the scores as floats,
                and copies of the dicts and the lists so that the record does not change afterwards.
        """
        return {
            "profile": self.profile,
            "question_length": self.question_length,
            "channels": {
                name: [[content_id, float(score)] for content_id, score in hits]
                for name, hits in self.channels.items()
            },
            "fused": list(self.fused),
            "reranked": [[content_id, float(score)] for content_id, score in self.reranked],
            "evidence": list(self.evidence),
            "threshold": None if self.threshold is None else float(self.threshold),
            "best_score": None if self.best_score is None else float(self.best_score),
            "degraded": self.degraded,
            "expanded_drifted": self.expanded_drifted,
            "latencies_ms": {name: float(value) for name, value in self.latencies_ms.items()},
            "models": dict(self.models),
        }

    def emit(self, logger: logging.Logger) -> None:
        """Write the record into the log as one info line, the record as JSON with sorted keys.

        Args:
            logger: The logger the retrieval writes to.
        """
        logger.info(LOG_MESSAGE, json.dumps(self.to_record(), sort_keys=True))

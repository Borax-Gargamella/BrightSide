"""What the diagnostic record of a retrieval holds: identifiers, numbers and timings only.

Nothing of what was asked comes out: `start` keeps the length of the question and nothing else, so
a question with personal data in it (RNF_LE_5) leaves no trace of itself in the record nor in the
line written by `emit`. Everything else is there, the candidates of each channel with their scores,
the order left by the fusion, the scores of the reranker, the chosen evidences, the time of each
phase and the models, and all of it serialises as JSON.
"""

import json
import logging
import time
import uuid

import pytest

from dao.assistant_dao_interface import Hit
from services.assistant.retrieval_log import RetrievalLog

QUESTION = "Mi chiamo Mario Rossi, codice fiscale RSSMRA80A01H501U, abito in via Roma 1"
"""A question with personal data in it, of which the record keeps the length only."""

PERSONAL_DATA = ("Mario", "RSSMRA80A01H501U", "via Roma")
"""What must appear neither in the record nor in the line written by `emit`."""

LOGGER_NAME = "services.assistant.retrieval_log"
"""The logger the tests hand to `emit`."""

SLEEP_SECONDS = 0.02
"""How long a phase of the tests lasts, long enough for its time to be more than zero."""

TOLERANCE_MS = 2.0
"""The milliseconds the time taken by a phase may differ by, the rounding included."""


def hit(content_id: int, score: float, channel: str = "dense") -> Hit:
    """One candidate of a channel, with a document id made up for the test."""
    return Hit(content_id=content_id, document_id=uuid.uuid4(), score=score, channel=channel)


def timed_phase(log: RetrievalLog, name: str) -> float:
    """Run one phase of `log` sleeping a while and return how long it took, in milliseconds."""
    started = time.perf_counter()
    with log.phase(name):
        time.sleep(SLEEP_SECONDS)
    return (time.perf_counter() - started) * 1000.0


def fill(log: RetrievalLog) -> None:
    """Fill every field of `log` the tests have something to fill it with."""
    log.add_channel("dense", [hit(11, 0.9123456), hit(12, 0.5)])
    log.add_channel("lexical", [hit(21, 0.25, channel="lexical")])
    log.fused = [11, 21, 12]
    log.reranked = [(21, 0.75), (11, 0.6), (12, 0.4)]
    log.evidence = [21, 11]
    log.threshold = 0.35
    log.best_score = 0.75
    log.degraded = True
    log.expanded_drifted = 2
    log.models = {"embedding": "bge-m3", "reranker": "bge-reranker-v2-m3"}


def test_log_contains_scores_and_latencies():
    log = RetrievalLog.start("structured", QUESTION)
    log.add_channel("dense", [hit(11, 0.9123456), hit(12, 0.5)])
    log.add_channel("lexical", [hit(21, 0.25, channel="lexical")])

    first = timed_phase(log, "embed")
    timed_phase(log, "rerank")
    second = timed_phase(log, "embed")

    log.fused = [11, 21, 12]
    log.reranked = [(21, 0.75), (11, 0.6), (12, 0.4)]
    log.evidence = [21, 11]
    log.best_score = 0.75

    record = json.loads(json.dumps(log.to_record(), sort_keys=True))

    assert record["profile"] == "structured"
    assert record["question_length"] == len(QUESTION)
    assert record["channels"] == {"dense": [[11, 0.912346], [12, 0.5]], "lexical": [[21, 0.25]]}
    assert record["fused"] == [11, 21, 12]
    assert record["reranked"] == [[21, 0.75], [11, 0.6], [12, 0.4]]
    assert record["evidence"] == [21, 11]
    assert record["threshold"] is None
    assert record["best_score"] == 0.75
    assert record["degraded"] is False
    assert record["expanded_drifted"] == 0
    assert record["models"] == {}
    assert record["latencies_ms"]["embed"] > 0
    assert record["latencies_ms"]["rerank"] > 0
    assert record["latencies_ms"]["embed"] == pytest.approx(first + second, abs=TOLERANCE_MS)


def test_log_never_contains_question_text(caplog):
    log = RetrievalLog.start("structured", QUESTION)
    fill(log)
    timed_phase(log, "embed")

    record = json.dumps(log.to_record(), sort_keys=True)
    with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
        log.emit(logging.getLogger(LOGGER_NAME))

    assert log.question_length == len(QUESTION)
    assert json.loads(record)["question_length"] == len(QUESTION)
    for marker in PERSONAL_DATA:
        assert marker not in record
        assert marker not in caplog.text


def test_emit_writes_one_info_line(caplog):
    log = RetrievalLog.start("b0", QUESTION)
    fill(log)
    with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
        log.emit(logging.getLogger(LOGGER_NAME))

    records = [record for record in caplog.records if record.name == LOGGER_NAME]

    message = records[0].getMessage()

    assert [record.levelno for record in records] == [logging.INFO]
    assert message == f"retrieval {json.dumps(log.to_record(), sort_keys=True)}"
    assert json.loads(message.removeprefix("retrieval "))["question_length"] == len(QUESTION)


def test_phase_records_time_even_on_error():
    log = RetrievalLog.start("structured", QUESTION)

    started = time.perf_counter()
    with pytest.raises(ValueError, match="the reranker did not answer"), log.phase("rerank"):
        time.sleep(SLEEP_SECONDS)
        raise ValueError("the reranker did not answer")
    elapsed = (time.perf_counter() - started) * 1000.0

    assert log.latencies_ms["rerank"] > 0
    assert log.latencies_ms["rerank"] == pytest.approx(elapsed, abs=TOLERANCE_MS)

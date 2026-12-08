"""Checks of the chat fakes the assistant tests share."""

import uuid

import pytest

from errors import ExternalServiceError
from tests.services.assistant.fakes import FakeChatLlm, FakeClock, make_evidence


def test_fake_chat_gives_replies_in_order_and_records_calls():
    clock = FakeClock()
    llm = FakeChatLlm([{"a": 1}, ExternalServiceError("llm")], clock=clock, seconds_per_call=2.5)

    assert llm.complete_json("sys", "user", schema={}, max_tokens=10) == {"a": 1}
    with pytest.raises(ExternalServiceError):
        llm.complete_json("sys2", "user2", schema={}, max_tokens=20, model="m")
    with pytest.raises(AssertionError):
        llm.complete_json("sys3", "user3", schema={}, max_tokens=30)

    assert [call["system"] for call in llm.calls] == ["sys", "sys2", "sys3"]
    assert llm.calls[1]["model"] == "m"
    assert clock.timer() == 7.5
    with pytest.raises(NotImplementedError):
        llm.complete("q", [])
    with pytest.raises(NotImplementedError):
        llm.embed(["t"], role="query")


def test_fake_clock_moves_only_by_hand():
    clock = FakeClock()
    start = clock.now()
    clock.advance(600)
    assert (clock.now() - start).total_seconds() == 600
    assert clock.timer() == 600


def test_make_evidence_labels_and_ids():
    evidence = make_evidence(3, texts=["a", "b", "c"])
    assert [e.label for e in evidence] == ["S1", "S2", "S3"]
    assert [e.content_id for e in evidence] == [101, 102, 103]
    assert evidence[1].document_id == uuid.UUID(int=2)
    assert evidence[2].heading_path == ["Capitolo 1", "Sezione 3"]
    assert evidence[0].text == "a"
    assert make_evidence(1, heading_path=["H"])[0].heading_path == ["H"]
    assert make_evidence(1)[0].text == "Testo della prova 1."

"""Opening, reading, clearing and closing the conversation of a user on the assistant fakes."""

import datetime
import hashlib
import hmac

import pytest

from models.answer import Answer
from models.conversation import Conversation
from models.question import Question
from services.assistant import messages
from services.assistant.assistant_support_service import MAX_WARNINGS
from services.assistant.owner_key import owner_key
from tests.services.assistant.service_fakes import (
    SECRET,
    make_service,
    no_material,
    refused_v1,
)

USER = 20260731
OTHER_USER = 20260732
SCREEN = "Home"
FIELD = "campo_note"
ANSWERED = "Che cos'è una CER?"
CITED = [
    {
        "n": number,
        "document": "Guida alle comunità energetiche",
        "path": ["Capitolo 1", f"Sezione {number}"],
        "summary": None,
        "link": f"/api/assistant/sources/{100 + number}",
    }
    for number in (1, 2, 3)
]
START = datetime.datetime(2026, 12, 5, 10, 0)


def _ask(assistant, text, *, v1=None, fallback=None):
    """One question of the citizen, with the verdict and the answer the fakes give it.

    Args:
        assistant: The service and its fakes.
        text: The question as the citizen sends it.
        v1: The verdict of the safety filter, the passing one when None.
        fallback: The answer without material; when given, the retrieval finds nothing.

    Returns:
        The reply the service gives the citizen.
    """
    if v1 is not None:
        assistant.classifier.v1.append(v1)
    evidence = assistant.retriever.evidence
    if fallback is not None:
        assistant.generator.fallbacks.append(fallback)
        assistant.retriever.evidence = []
    assistant.clock.advance(60)
    try:
        return assistant.service.handle_question(USER, text)
    finally:
        assistant.retriever.evidence = evidence


def _counts(database):
    """How many rows each table of the conversation has now.

    Args:
        database: The test database.

    Returns:
        The number of rows of the three tables, by table.
    """
    return {
        "conversations": database.session.query(Conversation).count(),
        "questions": database.session.query(Question).count(),
        "answers": database.session.query(Answer).count(),
    }


def test_tc_ai_1_36_44_start_creates_one_conversation_per_user(database):
    assistant = make_service(database)

    assistant.service.start_conversation(USER, SCREEN, None)
    again = assistant.service.start_conversation(USER, "comunita", FIELD)
    other = assistant.service.start_conversation(OTHER_USER, SCREEN, None)
    database.session.expire_all()

    assert database.session.query(Conversation).count() == 2
    by_key = {row.owner_key: row for row in database.session.query(Conversation).all()}
    assert sorted(by_key) == sorted([owner_key(USER, SECRET), owner_key(OTHER_USER, SECRET)])
    kept = by_key[owner_key(USER, SECRET)]
    assert (kept.screen, kept.source_field) == ("comunita", FIELD), "the last screen wins"
    assert (
        by_key[owner_key(OTHER_USER, SECRET)].screen,
        by_key[owner_key(OTHER_USER, SECRET)].source_field,
    ) == (SCREEN, None)
    assert again.history == [] and other.history == []


def test_tc_ai_1_36_owner_key_never_stores_user_id(database):
    assistant = make_service(database)

    assistant.service.start_conversation(USER, SCREEN, FIELD)
    database.session.expire_all()

    row = database.session.query(Conversation).one()
    expected = hmac.new(
        SECRET.encode("utf-8"), str(USER).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    assert row.owner_key == expected
    assert len(row.owner_key) == 64
    for column in Conversation.__table__.columns:
        if column.name == "owner_key":
            continue
        assert str(USER) not in str(getattr(row, column.name)), f"{column.name} holds the id"


def test_tc_ai_1_39_start_returns_history_with_outcomes_and_citations(database):
    assistant = make_service(database)
    questions = ["Una domanda con risposta", "Una domanda offensiva", "Una domanda fuori tema"]
    _ask(assistant, questions[0])
    _ask(assistant, questions[1], v1=refused_v1("OFFENSIVE"))
    _ask(assistant, questions[2], fallback=no_material(in_topic=False))

    view = assistant.service.start_conversation(USER, SCREEN, FIELD)

    assert view.ai_notice == messages.AI_NOTICE
    assert [exchange.question for exchange in view.history] == [
        questions[0],
        questions[1],
        questions[2],
    ]
    assert [exchange.outcome for exchange in view.history] == [
        "ANSWER",
        "REFUSED",
        "NOT_ANSWERED",
    ]
    assert [exchange.asked_at for exchange in view.history] == sorted(
        exchange.asked_at for exchange in view.history
    ), "the history is oldest first"
    answered = view.history[0]
    assert answered.answer == "Una CER condivide energia [1]."
    assert answered.citations == CITED
    assert [exchange.answer for exchange in view.history[1:]] == [None, None]
    assert [exchange.citations for exchange in view.history[1:]] == [[], []]
    assert view.blocked_until is None


def test_tc_ai_1_38_46_51_clear_does_not_reset_block_or_rate_limit(database):
    assistant = make_service(database)
    assistant.service.start_conversation(USER, SCREEN, FIELD)
    _ask(assistant, ANSWERED)
    conversation = assistant.dao.find_conversation(owner_key(USER, SECRET))
    blocked_until = START + datetime.timedelta(minutes=30)
    conversation.warnings = 2
    conversation.blocked_until = blocked_until
    conversation.rate_window_start = START
    conversation.rate_count = 7
    assistant.dao.save_conversation_state(conversation)
    database.session.expire_all()

    assistant.service.clear_conversation(USER)
    database.session.expire_all()

    assert _counts(database) == {"conversations": 1, "questions": 0, "answers": 0}
    kept = database.session.query(Conversation).one()
    assert (kept.warnings, kept.rate_count) == (2, 7)
    assert kept.blocked_until == blocked_until
    assert kept.rate_window_start == START

    view = assistant.service.start_conversation(USER, SCREEN, FIELD)
    assert view.history == []
    assert view.warnings_left == MAX_WARNINGS - 2
    assert view.blocked_until == blocked_until


def test_tc_ai_1_44_close_conversation_keeps_history(database):
    assistant = make_service(database)
    assistant.service.start_conversation(USER, SCREEN, None)
    _ask(assistant, ANSWERED)
    before = assistant.service.start_conversation(USER, SCREEN, None)
    counts = _counts(database)

    assistant.service.close_conversation(USER)
    assistant.service.close_conversation(OTHER_USER)
    database.session.expire_all()

    assert counts == {"conversations": 1, "questions": 1, "answers": 1}
    assert _counts(database) == counts
    assert assistant.service.start_conversation(USER, SCREEN, None) == before
    assert before.history[0].outcome == "ANSWER"
    assert assistant.service.start_conversation(OTHER_USER, SCREEN, None).history == []


def test_tc_ai_1_45_history_keeps_last_50_exchanges(database):
    assistant = make_service(database, max_exchanges=3)

    for index in range(1, 6):
        _ask(assistant, f"Domanda {index}")

    view = assistant.service.start_conversation(USER, SCREEN, None)
    database.session.expire_all()

    assert [exchange.question for exchange in view.history] == [
        "Domanda 3",
        "Domanda 4",
        "Domanda 5",
    ]
    assert _counts(database) == {"conversations": 1, "questions": 3, "answers": 3}


def _history(assistant, answered, refused):
    """Ask `answered` questions that get an answer, then `refused` that V1 refuses as offensive."""
    for index in range(answered):
        _ask(assistant, f"Domanda {index}")
    for _ in range(refused):
        _ask(assistant, "Siete degli incompetenti", v1=refused_v1("OFFENSIVE"))


def test_tc_ai_1_37_cleared_conversation_opens_empty(database):
    assistant = make_service(database)
    _history(assistant, 1, 0)
    assistant.service.clear_conversation(USER)

    view = assistant.service.start_conversation(USER, SCREEN, None)

    assert view.history == []
    assert view.warnings_left == MAX_WARNINGS
    assert view.blocked_until is None
    assert view.ai_notice == messages.AI_NOTICE


@pytest.mark.parametrize(
    ("answered", "refused", "warnings_left"),
    [
        (5, 0, MAX_WARNINGS),
        (3, 2, MAX_WARNINGS - 2),
        (50, 0, MAX_WARNINGS),
        (48, 2, MAX_WARNINGS - 2),
    ],
    ids=[
        "tc_ai_1_39_five",
        "tc_ai_1_40_five_two_warnings",
        "tc_ai_1_41_fifty",
        "tc_ai_1_42_fifty_two_warnings",
    ],
)
def test_tc_ai_1_39_to_42_history_and_warnings(database, answered, refused, warnings_left):
    assistant = make_service(database, rate_limit_per_hour=100)
    _history(assistant, answered, refused)

    view = assistant.service.start_conversation(USER, SCREEN, None)

    assert len(view.history) == answered + refused
    assert view.history[0].question == "Domanda 0"
    assert view.warnings_left == warnings_left
    assert view.blocked_until is None


@pytest.mark.parametrize("counters", [False, True], ids=["tc_ai_1_48_zero", "tc_ai_1_49_kept"])
def test_tc_ai_1_48_49_clear_of_an_empty_conversation(database, counters):
    assistant = make_service(database)
    _history(assistant, 1, 0)
    assistant.service.clear_conversation(USER)
    conversation = assistant.dao.find_conversation(owner_key(USER, SECRET))
    if counters:
        conversation.warnings = 2
        conversation.blocked_until = START + datetime.timedelta(minutes=30)
        conversation.rate_count = 7
        assistant.dao.save_conversation_state(conversation)
    database.session.expire_all()

    assistant.service.clear_conversation(USER)
    database.session.expire_all()

    assert _counts(database) == {"conversations": 1, "questions": 0, "answers": 0}
    kept = database.session.query(Conversation).one()
    expected = (2, 7, START + datetime.timedelta(minutes=30)) if counters else (0, 1, None)
    assert (kept.warnings, kept.rate_count, kept.blocked_until) == expected


def test_tc_ai_1_50_clear_deletes_the_exchanges(database):
    assistant = make_service(database)
    _history(assistant, 1, 0)

    assistant.service.clear_conversation(USER)
    database.session.expire_all()

    assert _counts(database) == {"conversations": 1, "questions": 0, "answers": 0}
    assert database.session.query(Conversation).one().warnings == 0


def test_tc_ai_1_52_clear_without_a_conversation_does_nothing(database):
    assistant = make_service(database)

    assistant.service.clear_conversation(USER)

    assert _counts(database) == {"conversations": 0, "questions": 0, "answers": 0}

"""Conversation persistence of `AssistantDAO`, on the SQLite of the tests."""

import datetime
import json

import pytest
from sqlalchemy import func, select

from dao.assistant_dao import AssistantDAO
from errors import DataPersistenceError
from models import (
    Answer,
    Conversation,
    KnowledgeBaseContent,
    OfficeContact,
    Question,
    StaticFaq,
    answer_content,
)

OWNER = "owner-key-0001"
OTHER_OWNER = "owner-key-0002"
START = datetime.datetime(2026, 12, 5, 10, 0)


def _content(text="Text of the chunk."):
    """A row of the index an answer can cite."""
    return KnowledgeBaseContent(title="Guida alle detrazioni", topic="Detrazioni", text=text)


def _exchange(dao, conversation, index, *, answer=True, contents=(), asked_at=None):
    """One exchange added to the conversation, `asked_at` one minute after the previous one.

    Args:
        dao: The DAO under test.
        conversation: The conversation the exchange goes into.
        index: The number in the text of the question, and its minute when `asked_at` is None.
        answer: Whether the question gets an answer too.
        contents: The ids of the contents the answer cites.
        asked_at: The moment the question was asked, instead of the one the index gives.

    Returns:
        The question the DAO gave back.
    """
    question = Question(
        text=f"Question {index}",
        asked_at=START + datetime.timedelta(minutes=index) if asked_at is None else asked_at,
    )
    answer_row = Answer(text=f"Answer {index}") if answer else None
    return dao.add_to_conversation(conversation, question, answer_row, contents)


def _counts(database):
    """How many rows each table of the conversation has now.

    Args:
        database: The test database.

    Returns:
        The number of rows of the three tables of an exchange, by table.
    """
    return {
        "questions": database.session.query(Question).count(),
        "answers": database.session.query(Answer).count(),
        "citations": database.session.scalar(select(func.count()).select_from(answer_content)),
    }


def test_get_or_create_returns_same_conversation_for_owner(database):
    dao = AssistantDAO(database.session)

    first = dao.get_or_create_conversation(OWNER, "home", None, START)
    other = dao.get_or_create_conversation(OTHER_OWNER, "incentivi", "campo_iva", START)
    again = dao.get_or_create_conversation(
        OWNER, "comunita", "campo_note", START + datetime.timedelta(hours=1)
    )
    database.session.expire_all()

    assert database.session.query(Conversation).count() == 2
    assert again.id == first.id
    kept = database.session.get(Conversation, first.id)
    assert kept.started_at == START, "an existing conversation keeps the moment it started at"
    assert (kept.screen, kept.source_field) == ("comunita", "campo_note")

    other_kept = database.session.get(Conversation, other.id)
    assert (other_kept.screen, other_kept.source_field) == ("incentivi", "campo_iva")
    assert other_kept.started_at == START


def test_add_to_conversation_stores_sources_as_json(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", None, START)
    contents = [_content("First chunk."), _content("Second chunk.")]
    database.session.add_all(contents)
    database.session.commit()
    cited = json.dumps(["S1", "S2"])

    question = Question(text="How much is the deduction?", asked_at=START)
    dao.add_to_conversation(
        conversation,
        question,
        Answer(text="About 50 per cent.", cited_sources=cited),
        [contents[0].id, contents[1].id, 9999],
    )
    database.session.expire_all()

    stored = database.session.query(Question).one()
    assert stored.text == "How much is the deduction?"
    assert json.loads(stored.answer.cited_sources) == ["S1", "S2"]
    assert [content.id for content in stored.answer.contents] == [contents[0].id, contents[1].id]
    assert _counts(database) == {"questions": 1, "answers": 1, "citations": 2}


def test_add_question_without_answer(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", None, START)

    dao.add_to_conversation(
        conversation, Question(text="A question with no answer.", asked_at=START)
    )
    database.session.expire_all()

    stored = database.session.query(Question).one()
    assert stored.conversation_id == conversation.id
    assert stored.answer is None
    assert _counts(database) == {"questions": 1, "answers": 0, "citations": 0}


def test_add_to_conversation_keeps_last_50_exchanges(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", None, START)
    content = _content()
    database.session.add(content)
    database.session.commit()

    for index in range(1, 53):
        dao.add_to_conversation(
            conversation,
            Question(text=f"Question {index}", asked_at=START + datetime.timedelta(minutes=index)),
            Answer(text=f"Answer {index}"),
            [content.id],
            50,
        )

    database.session.expire_all()
    kept = dao.list_exchanges(conversation)

    assert [question.text for question in kept] == [f"Question {index}" for index in range(3, 53)]
    assert [question.answer.text for question in kept] == [
        f"Answer {index}" for index in range(3, 53)
    ]
    assert _counts(database) == {"questions": 50, "answers": 50, "citations": 50}


def test_list_exchanges_oldest_first(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", None, START)
    tied = START + datetime.timedelta(minutes=10)

    _exchange(dao, conversation, 3, asked_at=tied + datetime.timedelta(minutes=10))
    first_tied = _exchange(dao, conversation, 2, asked_at=tied)
    _exchange(dao, conversation, 1, asked_at=tied, answer=False)

    database.session.expire_all()
    kept = dao.list_exchanges(conversation)

    assert [question.text for question in kept] == ["Question 2", "Question 1", "Question 3"]
    assert kept[0].id == first_tied.id, "the two at the same minute go by id"
    assert [question.answer.text if question.answer else None for question in kept] == [
        "Answer 2",
        None,
        "Answer 3",
    ]


def test_clear_exchanges_keeps_warnings_and_limits(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", "campo_note", START)
    content = _content()
    database.session.add(content)
    database.session.commit()
    _exchange(dao, conversation, 1, contents=[content.id])
    _exchange(dao, conversation, 2)

    conversation.warnings = 2
    conversation.blocked_until = START + datetime.timedelta(minutes=30)
    conversation.rate_window_start = START
    conversation.rate_count = 7
    dao.save_conversation_state(conversation)
    database.session.expire_all()

    dao.clear_exchanges(conversation)
    database.session.expire_all()

    assert _counts(database) == {"questions": 0, "answers": 0, "citations": 0}
    kept = database.session.query(Conversation).one()
    assert (kept.warnings, kept.rate_count) == (2, 7)
    assert kept.blocked_until == START + datetime.timedelta(minutes=30)
    assert kept.rate_window_start == START


def test_clear_exchanges_leaves_other_conversations_alone(database):
    dao = AssistantDAO(database.session)
    cleared = dao.get_or_create_conversation(OWNER, "home", None, START)
    other = dao.get_or_create_conversation(OTHER_OWNER, "incentivi", None, START)
    content = _content()
    database.session.add(content)
    database.session.commit()
    _exchange(dao, cleared, 1, contents=[content.id])
    kept_question = _exchange(dao, other, 2, contents=[content.id])

    dao.clear_exchanges(cleared)
    database.session.expire_all()

    assert dao.list_exchanges(cleared) == []
    assert [question.id for question in dao.list_exchanges(other)] == [kept_question.id]
    assert [content.id for content in dao.list_exchanges(other)[0].answer.contents] == [content.id]
    assert _counts(database) == {"questions": 1, "answers": 1, "citations": 1}


def test_save_conversation_state(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", "campo_note", START)

    conversation.warnings = 1
    conversation.blocked_until = START + datetime.timedelta(minutes=10)
    conversation.rate_window_start = START
    conversation.rate_count = 3
    dao.save_conversation_state(conversation)
    database.session.expire_all()

    kept = database.session.query(Conversation).one()
    assert (kept.warnings, kept.rate_count) == (1, 3)
    assert kept.blocked_until == START + datetime.timedelta(minutes=10)
    assert kept.rate_window_start == START
    assert kept.screen == "home"
    assert kept.source_field == "campo_note"


def test_find_conversation_returns_the_conversation_of_the_key(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", "campo_note", START)
    other = dao.get_or_create_conversation(OTHER_OWNER, "comunita", None, START)
    _exchange(dao, conversation, 1)

    assert dao.find_conversation(OWNER).id == conversation.id
    assert dao.find_conversation(OTHER_OWNER).id == other.id
    assert dao.find_conversation("owner-key-0003") is None
    database.session.expire_all()

    assert database.session.query(Conversation).count() == 2, "the lookup creates nothing"
    assert _counts(database) == {"questions": 1, "answers": 1, "citations": 0}


def test_list_static_faqs(database):
    dao = AssistantDAO(database.session)
    faqs = [StaticFaq(question=f"Domanda {n}", answer=f"Risposta {n}") for n in (1, 2, 3)]
    database.session.add_all(faqs)
    database.session.commit()

    stored = dao.list_static_faqs()

    assert [faq.id for faq in stored] == sorted(faq.id for faq in faqs)
    assert [faq.answer for faq in stored] == ["Risposta 1", "Risposta 2", "Risposta 3"]


def test_get_office_contacts(database):
    dao = AssistantDAO(database.session)
    contacts = [
        OfficeContact(office=f"Ufficio {n}", email=f"ufficio{n}@example.com", phone="040 000000")
        for n in (1, 2, 3)
    ]
    database.session.add_all(contacts)
    database.session.commit()

    stored = dao.get_office_contacts()

    assert [contact.id for contact in stored] == sorted(contact.id for contact in contacts)
    assert [contact.office for contact in stored] == ["Ufficio 1", "Ufficio 2", "Ufficio 3"]


def test_write_error_becomes_data_persistence_error(database):
    dao = AssistantDAO(database.session)
    conversation = dao.get_or_create_conversation(OWNER, "home", None, START)
    # A second row with the same `owner_key`, still pending in the session: the flush the
    # select of `get_or_create_conversation` triggers is what the database refuses.
    database.session.add(Conversation(owner_key=OWNER, screen="home", started_at=START))

    with pytest.raises(DataPersistenceError) as raised:
        dao.get_or_create_conversation(OWNER, "comunita", "campo_note", START)

    assert raised.value.code == "DATA_PERSISTENCE_ERROR"
    database.session.expire_all()
    kept = database.session.get(Conversation, conversation.id)
    assert database.session.query(Conversation).count() == 1
    assert (kept.screen, kept.source_field) == ("home", None), "the write was rolled back"

"""The state a conversation keeps about its owner: the key, the warnings, the limit.

These run on the in-memory SQLite database of `tests/conftest.py`, the models as they are.
"""

import datetime

import pytest
from sqlalchemy.exc import IntegrityError

from models import Conversation, Question

STARTED_AT = datetime.datetime(2026, 12, 5, 10, 0, tzinfo=datetime.UTC)
OWNER_KEY = "a" * 64


def _conversation(**kwargs) -> Conversation:
    """Conversation with the fields every one has, the extras of the state as keywords.

    Args:
        **kwargs: The fields of the state to set, `owner_key` first.

    Returns:
        The conversation, ready to be added to the session.
    """
    kwargs.setdefault("screen", "energy_sheet")
    kwargs.setdefault("started_at", STARTED_AT)
    return Conversation(**kwargs)


def _question(conversation) -> Question:
    """Question of a conversation, asked now: `asked_at` is left to the model.

    Args:
        conversation: The conversation the question belongs to.

    Returns:
        The question, ready to be added to the session.
    """
    return Question(text="Che cos'è una CER?", conversation=conversation)


def test_conversation_defaults(database):
    """A conversation saved without the state fields: the counters are zero and empty."""
    database.session.add(_conversation())
    database.session.commit()
    database.session.expire_all()

    saved = database.session.query(Conversation).one()
    assert saved.warnings == 0
    assert saved.rate_count == 0
    assert saved.blocked_until is None
    assert saved.owner_key is None


def test_owner_key_is_unique(database):
    """Two conversations cannot carry the same owner key: one conversation per user."""
    database.session.add(_conversation(owner_key=OWNER_KEY))
    database.session.commit()

    database.session.add(_conversation(owner_key=OWNER_KEY))
    with pytest.raises(IntegrityError):
        database.session.commit()


def test_two_conversations_without_owner_key_are_allowed(database):
    """The rows with no user are still valid: `owner_key` stays null, and nulls do not clash."""
    database.session.add(_conversation())
    database.session.commit()

    database.session.add(_conversation(screen="home"))
    database.session.commit()
    database.session.expire_all()

    keys = [conversation.owner_key for conversation in database.session.query(Conversation)]
    assert keys == [None, None]


def test_question_records_asked_at(database):
    """A question saved without `asked_at` gets the moment it was asked by the model."""
    conversation = _conversation(owner_key=OWNER_KEY)
    database.session.add(conversation)
    database.session.commit()

    database.session.add(_question(conversation))
    database.session.commit()
    database.session.expire_all()

    saved = database.session.query(Question).one()
    assert saved.asked_at is not None
    assert saved.conversation is conversation

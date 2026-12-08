"""The HTTP endpoints of the assistant: the identity, the body, the answers and the errors.

The controller is only HTTP, so every test runs on a fake service which answers what the test
prepared and records what it was asked: what comes back is the shape of the response, the status
codes being the ones the handlers of `errors` give. The identity is the access token of the seed
citizen; `tests/controllers/test_permissions.py` checks the other roles and the missing token.
"""

import datetime
import pathlib
import uuid

import pytest

import controllers.assistant_api as assistant_api
from errors import ConversationBlockedError, ExternalServiceError, RateLimitError
from models import Citizen
from seed import SEED_PASSWORD, seed_database
from services.assistant.answer_generator import CitedSource
from services.assistant.assistant_support_service import (
    AssistantReply,
    ConversationView,
    Exchange,
)

CITIZEN = "giulia@example.com"
"""The seed citizen every request is made as."""


def bearer(token: str) -> dict:
    """The `Authorization` header of a request with the given token.

    Args:
        token: The access token.

    Returns:
        dict: The headers of the request.
    """
    return {"Authorization": f"Bearer {token}"}


CONVERSATION = "/api/assistant/conversation"
"""The endpoint that opens the conversation of the user."""

QUESTIONS = "/api/assistant/conversation/questions"
"""The endpoint of one question."""

MESSAGES = "/api/assistant/conversation/messages"
"""The endpoint that clears the history of the conversation."""

FAQS = "/api/assistant/faqs"
"""The endpoint of the static FAQs."""

CONTACTS = "/api/assistant/contacts"

SOURCE = {
    "id": 101,
    "document": "Guida CER",
    "document_summary": "Guida alle comunità energetiche.",
    "path": ["Scambio sul posto"],
    "text": "Lo scambio sul posto è un servizio del GSE.",
    "summary": "Che cos'è lo scambio sul posto.",
}
"""One source listed under an answer, as the service reads it in full."""
"""The endpoint of the office contacts."""

NOW = datetime.datetime(2026, 2, 10, 9, 30, tzinfo=datetime.UTC)
"""The moment of the exchange the history shows."""

BLOCKED_AT = datetime.datetime(2026, 2, 10, 10, 0, tzinfo=datetime.UTC)
"""When a suspended conversation opens again."""

NOTICE = "Le risposte sono generate da un'intelligenza artificiale."
"""The notice above every generated answer, the service having it already."""

CITATION = CitedSource(
    n=1, chunk_id=101, doc_id=uuid.UUID(int=7), document="Guida CER", path=["Scambio sul posto"]
)
"""A source of an answer as the service gives it, `chunk_id` and `doc_id` included."""

SHOWN_CITATION = {
    "n": 1,
    "document": "Guida CER",
    "path": ["Scambio sul posto"],
    "summary": None,
    "link": "/api/assistant/sources/101",
}
"""The same source as the app shows it: number, document, path, summary and the link to read it."""

FAQ = {"id": 3, "question": "Da dove comincio?", "answer": "Dalla scheda dell'immobile."}
"""One static FAQ, as the service reads it from the database."""

CONTACT = {"office": "Ufficio energia", "email": "energia@comune.it", "phone": "02 1234"}
"""One office the citizen may write to."""

DEFAULT_VIEW = ConversationView(ai_notice=NOTICE, history=[], warnings_left=3, blocked_until=None)
"""What the fake service answers when the test does not prepare its own view."""

DEFAULT_REPLY = AssistantReply(
    outcome="ANSWER",
    reason=None,
    message=None,
    answer=None,
    citations=[],
    suggested_section=None,
    faq_link=None,
    contacts=[],
    topics=[],
    warnings_left=3,
    blocked_until=None,
)
"""What the fake service answers to a question when the test does not prepare its own reply."""

ANSWER = AssistantReply(
    outcome="ANSWER",
    reason=None,
    message=None,
    answer="Una CER condivide l'energia [1].",
    citations=[CITATION],
    suggested_section="La mia scheda",
    faq_link=None,
    contacts=[],
    topics=[],
    warnings_left=3,
    blocked_until=None,
)
"""The answer the service gives when the question gets one."""

NOT_ANSWERED = AssistantReply(
    outcome="NOT_ANSWERED",
    reason="NOT_IN_KB",
    message="Non ho trovato una risposta nei contenuti ufficiali.",
    answer=None,
    citations=[],
    suggested_section=None,
    faq_link="/api/assistant/faqs",
    contacts=[],
    topics=[],
    warnings_left=3,
    blocked_until=None,
)
"""The answer for a question the knowledge base has no answer to."""

REFUSED = AssistantReply(
    outcome="REFUSED",
    reason="OFFENSIVE",
    message="Non posso rispondere a questa domanda.",
    answer=None,
    citations=[],
    suggested_section=None,
    faq_link=None,
    contacts=[],
    topics=[],
    warnings_left=2,
    blocked_until=None,
)
"""The answer the safety filter gives to a question it blocks."""


class FakeService:
    """The assistant service the endpoints are run on: it answers what the test prepares.

    Args:
        view: What opening the conversation answers.
        reply: What one question answers.
        faqs: What the list of the static FAQs answers.
        contacts: What the list of the offices answers.
        error: The error every method raises, None when the service answers.
    """

    def __init__(self, view=None, reply=None, faqs=None, contacts=None, error=None):
        self.view = DEFAULT_VIEW if view is None else view
        self.reply = DEFAULT_REPLY if reply is None else reply
        self.faqs = [] if faqs is None else faqs
        self.contacts = [] if contacts is None else contacts
        self.sources = {}
        self.error = error
        self.calls = []

    def start_conversation(self, user_id, screen, field):
        self.calls.append(("start_conversation", (user_id, screen, field)))
        if self.error is not None:
            raise self.error
        return self.view

    def handle_question(self, user_id, text):
        self.calls.append(("handle_question", (user_id, text)))
        if self.error is not None:
            raise self.error
        return self.reply

    def clear_conversation(self, user_id):
        self.calls.append(("clear_conversation", (user_id,)))
        if self.error is not None:
            raise self.error

    def list_faqs(self):
        self.calls.append(("list_faqs", ()))
        if self.error is not None:
            raise self.error
        return self.faqs

    def list_contacts(self):
        self.calls.append(("list_contacts", ()))
        if self.error is not None:
            raise self.error
        return self.contacts

    def get_source(self, content_id):
        self.calls.append(("get_source", (content_id,)))
        if self.error is not None:
            raise self.error
        return self.sources.get(content_id)


@pytest.fixture
def token(client, database):
    """The headers of a request of the seed citizen, logged in on the seed data."""
    seed_database()
    response = client.post("/api/user/login", json={"username": CITIZEN, "password": SEED_PASSWORD})
    assert response.status_code == 200
    return bearer(response.get_json()["token"])


@pytest.fixture
def citizen_id(database):
    """The id of the seed citizen, as the service receives it."""
    return str(database.session.query(Citizen).filter_by(email=CITIZEN).one().id)


@pytest.fixture
def fake(monkeypatch):
    """The fake service every endpoint of the controller is run on."""
    service = FakeService()
    monkeypatch.setattr(assistant_api, "_service", lambda: service)
    return service


def test_open_conversation_returns_the_history_with_iso_dates(client, fake, token, citizen_id):
    fake.view = ConversationView(
        ai_notice=NOTICE,
        history=[Exchange("Che cos'è una CER?", NOW, "ANSWER", "Sì [1].", [CITATION])],
        warnings_left=2,
        blocked_until=BLOCKED_AT,
    )

    response = client.put(
        CONVERSATION, json={"screen": "Impianto", "field": "Comune"}, headers=token
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "ai_notice": NOTICE,
        "history": [
            {
                "question": "Che cos'è una CER?",
                "asked_at": "2026-02-10T09:30:00+00:00",
                "outcome": "ANSWER",
                "answer": "Sì [1].",
                "citations": [SHOWN_CITATION],
            }
        ],
        "warnings_left": 2,
        "blocked_until": "2026-02-10T10:00:00+00:00",
    }
    assert fake.calls == [("start_conversation", (citizen_id, "Impianto", "Comune"))]


def test_open_conversation_without_history_answers_empty_lists(client, fake, token, citizen_id):
    response = client.put(CONVERSATION, json={"screen": "Home", "field": None}, headers=token)

    assert response.status_code == 200
    assert response.get_json() == {
        "ai_notice": NOTICE,
        "history": [],
        "warnings_left": 3,
        "blocked_until": None,
    }
    assert fake.calls == [("start_conversation", (citizen_id, "Home", None))]


def test_question_answer_keeps_only_number_document_and_path(client, fake, token):
    fake.reply = ANSWER

    response = client.post(QUESTIONS, json={"text": "Come funziona lo scambio?"}, headers=token)

    assert response.status_code == 200
    assert response.get_json() == {
        "outcome": "ANSWER",
        "reason": None,
        "message": None,
        "answer": "Una CER condivide l'energia [1].",
        "citations": [SHOWN_CITATION],
        "suggested_section": "La mia scheda",
        "faq_link": None,
        "contacts": [],
        "topics": [],
        "warnings_left": 3,
        "blocked_until": None,
    }


def test_question_not_answered_shows_the_faq_link(client, fake, token):
    fake.reply = NOT_ANSWERED

    response = client.post(QUESTIONS, json={"text": "Ma il GSE?"}, headers=token)

    assert response.status_code == 200
    body = response.get_json()
    assert body["outcome"] == "NOT_ANSWERED"
    assert body["reason"] == "NOT_IN_KB"
    assert body["faq_link"] == "/api/assistant/faqs"
    assert body["contacts"] == []
    assert body["citations"] == []


def test_question_refused_shows_the_fixed_text(client, fake, token):
    fake.reply = REFUSED

    response = client.post(QUESTIONS, json={"text": "Una domanda scortese"}, headers=token)

    assert response.status_code == 200
    body = response.get_json()
    assert body["outcome"] == "REFUSED"
    assert body["reason"] == "OFFENSIVE"
    assert body["message"] == "Non posso rispondere a questa domanda."
    assert body["warnings_left"] == 2


def test_question_answer_shows_the_contacts_and_the_topics(client, fake, token):
    fake.reply = AssistantReply(
        outcome="NOT_ANSWERED",
        reason="OUT_OF_SCOPE",
        message="Posso aiutarti solo su fotovoltaico.",
        answer=None,
        citations=[],
        suggested_section=None,
        faq_link="/api/assistant/faqs",
        contacts=[CONTACT],
        topics=["comunità energetiche rinnovabili (CER)"],
        warnings_left=3,
        blocked_until=None,
    )

    response = client.post(QUESTIONS, json={"text": "Chi fa le multe?"}, headers=token)

    assert response.get_json()["contacts"] == [CONTACT]
    assert response.get_json()["topics"] == ["comunità energetiche rinnovabili (CER)"]


def test_delete_messages_answers_no_content_and_clears(client, fake, token, citizen_id):
    response = client.delete(MESSAGES, headers=token)

    assert response.status_code == 204
    assert response.data == b""
    assert fake.calls == [("clear_conversation", (citizen_id,))]


def test_faqs_are_the_ones_the_service_lists(client, fake, token):
    fake.faqs = [FAQ]

    response = client.get(FAQS, headers=token)

    assert response.status_code == 200
    assert response.get_json() == [FAQ]
    assert fake.calls == [("list_faqs", ())]


def test_contacts_are_the_ones_the_service_lists(client, fake, token):
    fake.contacts = [CONTACT]

    response = client.get(CONTACTS, headers=token)

    assert response.status_code == 200
    assert response.get_json() == [CONTACT]
    assert fake.calls == [("list_contacts", ())]


def test_open_conversation_without_screen_is_invalid(client, fake, token):
    response = client.put(CONVERSATION, json={"field": "Comune"}, headers=token)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["screen"]
    assert fake.calls == []


def test_question_without_text_is_invalid(client, fake, token):
    response = client.post(QUESTIONS, json={}, headers=token)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["text"]
    assert fake.calls == []


def test_question_with_a_body_that_is_not_json_is_invalid(client, fake, token):
    response = client.post(QUESTIONS, data="not json", headers=token)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["text"]
    assert fake.calls == []


def test_blocked_conversation_answers_409_with_the_hour(client, fake, token):
    fake.error = ConversationBlockedError(BLOCKED_AT)

    response = client.post(QUESTIONS, json={"text": "Una domanda"}, headers=token)

    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "CONVERSATION_BLOCKED"
    assert response.get_json()["error"]["blocked_until"] == "2026-02-10T10:00:00+00:00"


def test_hour_over_answers_429(client, fake, token):
    fake.error = RateLimitError()

    response = client.post(QUESTIONS, json={"text": "Una domanda"}, headers=token)

    assert response.status_code == 429
    assert response.get_json()["error"]["code"] == "RATE_LIMITED"


def test_service_not_answering_answers_503(client, fake, token):
    fake.error = ExternalServiceError("llm")

    response = client.post(QUESTIONS, json={"text": "Una domanda"}, headers=token)

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "EXTERNAL_SERVICE_ERROR"


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Token abc"}, bearer("not-a-token"), bearer("dev-42")],
    ids=["no-header", "wrong-scheme", "invalid-token", "old-dev-token"],
)
def test_a_request_without_a_valid_token_is_refused(client, database, fake, headers):
    response = client.get(FAQS, headers=headers)

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "UNAUTHORIZED"
    assert fake.calls == []


def test_a_request_of_another_role_is_forbidden(client, database, fake, token):
    seed_database()
    response = client.post(
        "/api/user/login",
        json={"username": "comune.cicciano@example.com", "password": SEED_PASSWORD},
    )

    response = client.get(FAQS, headers=bearer(response.get_json()["token"]))

    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "FORBIDDEN"
    assert fake.calls == []


def test_assistant_api_uses_only_the_service():
    source = pathlib.Path(assistant_api.__file__).read_text(encoding="utf-8")
    imports = [line for line in source.splitlines() if line.startswith(("import ", "from "))]

    assert [line for line in imports if "dao" in line] == []
    assert "from services.assistant.factory import build_assistant_service" in imports


def test_the_service_receives_the_id_of_the_token(client, fake, token, citizen_id):
    client.put(CONVERSATION, json={"screen": "Home"}, headers=token)
    client.post(QUESTIONS, json={"text": "Una domanda"}, headers=token)
    client.delete(MESSAGES, headers=token)
    client.get(FAQS, headers=token)
    client.get(CONTACTS, headers=token)

    assert fake.calls == [
        ("start_conversation", (citizen_id, "Home", None)),
        ("handle_question", (citizen_id, "Una domanda")),
        ("clear_conversation", (citizen_id,)),
        ("list_faqs", ()),
        ("list_contacts", ()),
    ]


def test_identity_is_checked_before_the_body(client):
    response = client.put("/api/assistant/conversation", json={})

    assert response.status_code == 401


def test_a_listed_source_is_read_in_full(client, fake, token):
    fake.sources = {101: SOURCE}

    response = client.get("/api/assistant/sources/101", headers=token)

    assert response.status_code == 200
    assert response.get_json() == SOURCE
    assert fake.calls == [("get_source", (101,))]


def test_a_source_the_index_does_not_have_is_not_found(client, fake, token):
    response = client.get("/api/assistant/sources/999", headers=token)

    assert response.status_code == 404
    assert fake.calls == [("get_source", (999,))]


def test_a_source_needs_the_token(client, fake):
    response = client.get("/api/assistant/sources/101")

    assert response.status_code == 401
    assert fake.calls == []

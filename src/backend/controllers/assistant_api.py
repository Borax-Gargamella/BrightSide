"""The REST endpoints of the assistant: the conversation and the two static lists (UC_AI_1).

The controller is only HTTP: it reads who is asking from the access token (`@role_required`, only
the citizen, `docs/conventions.md` 3.5), hands the request to the assistant service and answers
with what the service gives back. Nothing of the flow lives here, the service being the one that
decides; the errors the service raises — a request without the data it needs, a conversation
suspended, the hour being over, a service not answering — are turned into their response by the
handlers of `errors`.
"""

import datetime

from flask import Blueprint, abort, g, jsonify, request

from controllers.auth import role_required
from errors import InvalidDataError
from models.credentials import Role
from services.assistant.answer_generator import CitedSource
from services.assistant.assistant_support_service import (
    AssistantReply,
    AssistantSupportService,
    Exchange,
)
from services.assistant.factory import build_assistant_service

assistant_blueprint = Blueprint("assistant", __name__, url_prefix="/api/assistant")
"""The endpoints of the assistant, all of them under `/api/assistant`."""


def _service() -> AssistantSupportService:
    """The assistant service this request is answered with, built from the configuration.

    The tests put their own service here, the one they answer with.

    Returns:
        AssistantSupportService: The service the endpoints hand all their work to.
    """
    return build_assistant_service()


def _user_id() -> str:
    """The id of the citizen the access token of the request belongs to.

    `@role_required` has already checked the token and the role and written the user in `g.user`.

    Returns:
        str: The id of the citizen, as the service takes it.
    """
    return str(g.user["user_id"])


def _body(field: str) -> dict:
    """The JSON body of the request, which has to carry the field asked for.

    Args:
        field: The name of the field the body cannot do without, the one the error names.

    Returns:
        dict: The body of the request, the field being there and not empty.

    Raises:
        InvalidDataError: The body is not JSON, or the field is missing or left empty.
    """
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not str(body.get(field) or "").strip():
        raise InvalidDataError(fields=[field])
    return body


def _iso(moment: datetime.datetime | None) -> str | None:
    """The moment as the app reads it, an ISO 8601 text, None when there is no moment.

    Args:
        moment: The moment, an aware datetime when there is one.

    Returns:
        str: The moment in ISO 8601, None when the app has nothing to show.
    """
    return moment.isoformat() if moment is not None else None


def _citation(source: CitedSource | dict) -> dict:
    """One source listed under an answer, as the app shows it.

    Args:
        source: The source of a new answer, or of a stored one as the history gives it.

    Returns:
        dict: The number the citizen sees, the title of the document, the headings it sits under,
            the summary of the chunk and the link where the source is read in full.
    """
    if isinstance(source, dict):
        return {key: source.get(key) for key in ("n", "document", "path", "summary", "link")}
    return {
        "n": source.n,
        "document": source.document,
        "path": list(source.path),
        "summary": source.summary,
        "link": source.link,
    }


def _exchange(exchange: Exchange) -> dict:
    """One exchange of the history, as the app shows it when the conversation opens.

    Args:
        exchange: The exchange, the question being the one the citizen asked.

    Returns:
        dict: The question, when it was asked, what it got and the sources of the answer.
    """
    return {
        "question": exchange.question,
        "asked_at": _iso(exchange.asked_at),
        "outcome": exchange.outcome,
        "answer": exchange.answer,
        "citations": [_citation(source) for source in exchange.citations],
    }


def _reply(reply: AssistantReply) -> dict:
    """What one question got, as the app shows it, the sources being the ones to show.

    Args:
        reply: What the flow ended with, the answer or the fixed text of the outcome.

    Returns:
        dict: The outcome, its reason and its text, the answer with its sources, the section to
            suggest, the link to the FAQs, the contacts and the topics, the warnings left and the
            block.
    """
    return {
        "outcome": reply.outcome,
        "reason": reply.reason,
        "message": reply.message,
        "answer": reply.answer,
        "citations": [_citation(source) for source in reply.citations],
        "suggested_section": reply.suggested_section,
        "faq_link": reply.faq_link,
        "contacts": reply.contacts,
        "topics": reply.topics,
        "warnings_left": reply.warnings_left,
        "blocked_until": _iso(reply.blocked_until),
    }


@assistant_blueprint.put("/conversation")
@role_required(Role.CITIZEN)
def open_conversation():
    """Open the conversation of the user, the screen it is opened from being written down.

    Body: `{"screen": "...", "field": "..."}`, the field being the one the help icon was clicked
    on, `null` when the conversation was opened from a screen.

    Returns:
        Response: 200 with the notice, the history of the conversation, the warnings left and the
            moment it opens again when it is suspended.

    Raises:
        UnauthorizedError: The access token of the request is missing or not valid.
        ForbiddenError: The token is not of a citizen.
        InvalidDataError: The screen is missing or left empty.
    """
    user_id = _user_id()
    body = _body("screen")
    view = _service().start_conversation(user_id, body["screen"], body.get("field"))
    return jsonify(
        {
            "ai_notice": view.ai_notice,
            "history": [_exchange(exchange) for exchange in view.history],
            "warnings_left": view.warnings_left,
            "blocked_until": _iso(view.blocked_until),
        }
    )


@assistant_blueprint.post("/conversation/questions")
@role_required(Role.CITIZEN)
def ask_question():
    """Ask one question to the assistant, the answer being whatever the flow gives.

    Body: `{"text": "..."}`, the question of the citizen.

    Returns:
        Response: 200 with the outcome, the fixed text or the answer, the sources with their
            number, the link to the FAQs and the contacts the outcome asks for, the warnings left
            and the moment the conversation opens again when it is suspended.

    Raises:
        UnauthorizedError: The access token of the request is missing or not valid.
        ForbiddenError: The token is not of a citizen.
        InvalidDataError: The body is not JSON or the question is missing or left empty.
        ConversationBlockedError: The conversation of the user is still suspended.
        RateLimitError: The questions of this hour for this user being over.
        ExternalServiceError: A model failed or the time of the question ran out.
    """
    user_id = _user_id()
    body = _body("text")
    return jsonify(_reply(_service().handle_question(user_id, body["text"])))


@assistant_blueprint.delete("/conversation/messages")
@role_required(Role.CITIZEN)
def clear_messages():
    """Delete every exchange of the conversation of the user, the counters staying as they are.

    Returns:
        Response: 204, with no body: there is nothing left to show.

    Raises:
        UnauthorizedError: The access token of the request is missing or not valid.
        ForbiddenError: The token is not of a citizen.
    """
    _service().clear_conversation(_user_id())
    return "", 204


@assistant_blueprint.get("/faqs")
@role_required(Role.CITIZEN)
def list_faqs():
    """The static FAQs the assistant shows when it has no answer.

    Returns:
        Response: 200 with one entry per FAQ, `id`, `question` and `answer`.

    Raises:
        UnauthorizedError: The access token of the request is missing or not valid.
        ForbiddenError: The token is not of a citizen.
    """
    return jsonify(_service().list_faqs())


@assistant_blueprint.get("/sources/<int:content_id>")
@role_required(Role.CITIZEN)
def get_source(content_id: int):
    """One source listed under an answer, read in full.

    Returns:
        Response: 200 with `id`, `document`, `document_summary`, `path`, `text` and `summary`.

    Raises:
        UnauthorizedError: The access token of the request is missing or not valid.
        ForbiddenError: The token is not of a citizen.
        NotFound: The index has no such content (404).
    """
    source = _service().get_source(content_id)
    if source is None:
        abort(404)
    return jsonify(source)


@assistant_blueprint.get("/contacts")
@role_required(Role.CITIZEN)
def list_contacts():
    """The offices the citizen is sent to when the assistant cannot answer.

    Returns:
        Response: 200 with one entry per office, `office`, `email` and `phone`.

    Raises:
        UnauthorizedError: The access token of the request is missing or not valid.
        ForbiddenError: The token is not of a citizen.
    """
    return jsonify(_service().list_contacts())

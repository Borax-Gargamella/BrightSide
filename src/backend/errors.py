"""Application exceptions and the handlers that turn them into JSON errors.

Format and table: `docs/conventions.md` section 4.1.
"""

import datetime
from zoneinfo import ZoneInfo

from flask import Flask, Response, jsonify
from werkzeug.exceptions import HTTPException

SYSTEM_ERROR_MESSAGE = "Errore di sistema, riprovare più tardi"

HTTP_ERROR_MESSAGES = {
    400: "Richiesta non valida",
    401: "Autenticazione richiesta",
    403: "Operazione non consentita",
    404: "Risorsa non trovata",
    405: "Metodo non consentito",
    409: "Conflitto con lo stato attuale della risorsa",
    413: "Richiesta troppo grande",
    415: "Formato della richiesta non supportato",
    429: "Troppe richieste, riprovare più tardi",
}


class BrightSideError(Exception):
    """Base class of every error that the backend reports to the clients.

    Attributes:
        status: HTTP status code of the response.
        code: Stable English code that the clients can test.
        message: Italian text shown to the user.
        fields: Names of the invalid request fields; empty when the error is not about fields.
    """

    status = 500
    code = "INTERNAL_ERROR"
    message = SYSTEM_ERROR_MESSAGE

    def __init__(self, message: str | None = None, fields: list[str] | None = None) -> None:
        """Create the error, optionally overriding the default message.

        Args:
            message: Italian text for the user; the class default when None.
            fields: Names of the invalid request fields.
        """
        if message is not None:
            self.message = message
        self.fields = list(fields) if fields else []
        super().__init__(self.message)

    def to_dict(self) -> dict:
        """Return the JSON body of the error response."""
        return {"error": {"code": self.code, "message": self.message, "fields": self.fields}}


class InvalidDataError(BrightSideError):
    """Missing or invalid data in a request."""

    status = 400
    code = "INVALID_DATA"
    message = "Dati non validi, controllare i campi evidenziati"


class InconsistentDatesError(BrightSideError):
    """Dates that are valid one by one but inconsistent with each other."""

    status = 400
    code = "INCONSISTENT_DATES"
    message = "Le date inserite non sono coerenti"


class UnauthorizedError(BrightSideError):
    """Request without a valid access token, or login with wrong credentials."""

    status = 401
    code = "UNAUTHORIZED"
    message = "Autenticazione richiesta"


class ForbiddenError(BrightSideError):
    """Authenticated user who may not do the operation: wrong role or disabled account."""

    status = 403
    code = "FORBIDDEN"
    message = "Operazione non consentita"


class NotFoundError(BrightSideError):
    """Data that does not exist, for example an unknown id in the path."""

    status = 404
    code = "NOT_FOUND"
    message = "Risorsa non trovata"


class ConflictError(BrightSideError):
    """Data that clashes with data already saved, for example an e-mail already registered."""

    status = 409
    code = "CONFLICT"
    message = "Dati già presenti nel sistema"


class DataPersistenceError(BrightSideError):
    """Data that could not be saved."""

    status = 500
    code = "DATA_PERSISTENCE_ERROR"
    message = SYSTEM_ERROR_MESSAGE


class UngroundedAnswerError(BrightSideError):
    """Assistant answer not supported by the knowledge base contents."""

    status = 502
    code = "UNGROUNDED_ANSWER"
    message = "Informazione non disponibile, contattare gli uffici competenti"


class DatabaseConnectionError(BrightSideError):
    """Database that cannot be reached."""

    status = 503
    code = "DATABASE_CONNECTION_ERROR"
    message = "Impossibile connettersi al database, riprovare più tardi"


class ExternalServiceError(BrightSideError):
    """Third-party service (PVGIS, maps, e-mail, LLM) that failed, timed out or answered badly.

    Attributes:
        service: Name of the connector, for example "pvgis". It is for the logs and is not
            sent to the client.
    """

    status = 503
    code = "EXTERNAL_SERVICE_ERROR"
    message = "Servizio esterno non disponibile, riprovare più tardi"

    def __init__(self, service: str, message: str | None = None) -> None:
        """Create the error for a connector, optionally overriding the default message.

        Args:
            service: Name of the connector, for example "pvgis".
            message: Italian text for the user; the class default when None.
        """
        self.service = service
        super().__init__(message)

    def __reduce__(self) -> tuple:
        """Rebuild the error with its service and message when copied or pickled."""
        return (type(self), (self.service, self.message))


class ConversationBlockedError(BrightSideError):
    """Chat that is suspended because the user sent messages that are not allowed.

    Attributes:
        blocked_until: When the chat opens again, as an aware datetime; the service keeps it in
            UTC. It is sent to the client in the body, so that the app can count the time left.
        message_template: Italian text with the `{ora}` placeholder, which is filled with the
            hour in Italian local time.
    """

    status = 409
    code = "CONVERSATION_BLOCKED"
    message_template = "Chat sospesa fino alle {ora} per messaggi non consentiti"

    def __init__(self, blocked_until: datetime.datetime) -> None:
        """Create the error for a chat that is still suspended.

        Args:
            blocked_until: When the chat opens again, an aware datetime (UTC in the service).
                The message shows the same moment in Italian local time.
        """
        self.blocked_until = blocked_until
        ora = blocked_until.astimezone(ZoneInfo("Europe/Rome")).strftime("%H:%M")
        super().__init__(self.message_template.format(ora=ora))

    def to_dict(self) -> dict:
        """Return the JSON body of the error response, with the hour the chat opens again."""
        body = super().to_dict()
        body["error"]["blocked_until"] = self.blocked_until.isoformat()
        return body

    def __reduce__(self) -> tuple:
        """Rebuild the error with its hour when copied or pickled."""
        return (type(self), (self.blocked_until,))


class RateLimitError(BrightSideError):
    """Hourly limit on the questions of a chat that the user went over."""

    status = 429
    code = "RATE_LIMITED"
    message = "Hai fatto troppe domande nell'ultima ora, riprova più tardi"


def _error_response(status: int, code: str, message: str) -> Response:
    """Build a JSON error response, in the shared format, for an error that is not about fields."""
    response = jsonify({"error": {"code": code, "message": message, "fields": []}})
    response.status_code = status
    return response


def register_error_handlers(app: Flask) -> None:
    """Register the handlers that turn every exception into a JSON error.

    Args:
        app: The application to register the handlers on.
    """

    @app.errorhandler(BrightSideError)
    def handle_brightside_error(error: BrightSideError) -> Response:
        response = jsonify(error.to_dict())
        response.status_code = error.status
        return response

    @app.errorhandler(HTTPException)
    def handle_http_exception(error: HTTPException) -> Response:
        status = error.code or 500
        name = (error.name or "HTTP error").upper().replace("'", "")
        code = name.replace(" ", "_").replace("-", "_")
        default = SYSTEM_ERROR_MESSAGE if status >= 500 else HTTP_ERROR_MESSAGES[400]
        response = _error_response(status, code, HTTP_ERROR_MESSAGES.get(status, default))
        valid_methods = getattr(error, "valid_methods", None)
        if valid_methods:
            response.headers["Allow"] = ", ".join(valid_methods)
        return response

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception) -> Response:
        app.logger.exception("Unexpected error: %s", error)
        return _error_response(500, "INTERNAL_ERROR", SYSTEM_ERROR_MESSAGE)

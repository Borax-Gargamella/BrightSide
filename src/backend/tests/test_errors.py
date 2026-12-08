import datetime

import pytest

from app import create_app
from config import TestConfig
from errors import (
    BrightSideError,
    ConversationBlockedError,
    DatabaseConnectionError,
    DataPersistenceError,
    ExternalServiceError,
    InconsistentDatesError,
    InvalidDataError,
    RateLimitError,
    UngroundedAnswerError,
)

EXPECTED = [
    (BrightSideError, 500, "INTERNAL_ERROR", "Errore di sistema, riprovare più tardi"),
    (InvalidDataError, 400, "INVALID_DATA", "Dati non validi, controllare i campi evidenziati"),
    (InconsistentDatesError, 400, "INCONSISTENT_DATES", "Le date inserite non sono coerenti"),
    (DataPersistenceError, 500, "DATA_PERSISTENCE_ERROR", "Errore di sistema, riprovare più tardi"),
    (
        UngroundedAnswerError,
        502,
        "UNGROUNDED_ANSWER",
        "Informazione non disponibile, contattare gli uffici competenti",
    ),
    (
        DatabaseConnectionError,
        503,
        "DATABASE_CONNECTION_ERROR",
        "Impossibile connettersi al database, riprovare più tardi",
    ),
]


@pytest.fixture
def error_app():
    app = create_app(TestConfig)

    for error_class, *_ in EXPECTED:

        def raise_error(error_class=error_class):
            raise error_class()

        app.add_url_rule(
            f"/raise/{error_class.__name__}", endpoint=error_class.__name__, view_func=raise_error
        )

    @app.route("/raise/with-fields")
    def raise_with_fields():
        raise InvalidDataError("Compilare il nome", fields=["name", "opening_date"])

    @app.route("/raise/unexpected")
    def raise_unexpected():
        raise RuntimeError("secret internal detail")

    @app.route("/only-get", methods=["GET"])
    def only_get():
        return "ok"

    return app


@pytest.fixture
def error_client(error_app):
    return error_app.test_client()


@pytest.mark.parametrize(
    ("error_class", "status", "code", "message"),
    EXPECTED,
    ids=[row[0].__name__ for row in EXPECTED],
)
def test_brightside_error_returns_status_and_json_body(
    error_client, error_class, status, code, message
):
    response = error_client.get(f"/raise/{error_class.__name__}")

    assert response.status_code == status
    assert response.is_json
    assert response.get_json() == {"error": {"code": code, "message": message, "fields": []}}


def test_brightside_error_keeps_custom_message_and_fields(error_client):
    response = error_client.get("/raise/with-fields")

    assert response.status_code == 400
    assert response.get_json() == {
        "error": {
            "code": "INVALID_DATA",
            "message": "Compilare il nome",
            "fields": ["name", "opening_date"],
        }
    }


def test_unknown_url_returns_404_not_found(error_client):
    response = error_client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.get_json() == {
        "error": {"code": "NOT_FOUND", "message": "Risorsa non trovata", "fields": []}
    }


def test_wrong_method_returns_405_method_not_allowed(error_client):
    response = error_client.post("/only-get")

    assert response.status_code == 405
    assert response.get_json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert response.get_json()["error"]["message"] == "Metodo non consentito"
    assert "GET" in response.headers["Allow"]


def test_unexpected_exception_returns_500_without_stack_trace(error_client, caplog):
    response = error_client.get("/raise/unexpected")

    assert response.status_code == 500
    assert response.get_json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Errore di sistema, riprovare più tardi",
            "fields": [],
        }
    }
    body = response.get_data(as_text=True)
    assert "Traceback" not in body
    assert "secret internal detail" not in body
    assert "RuntimeError" not in body
    assert any(record.exc_info for record in caplog.records)


def test_external_service_error_returns_503_without_the_service_name():
    app = create_app(TestConfig)

    @app.route("/raise/external")
    def raise_external():
        raise ExternalServiceError(
            "pvgis", "Il servizio di calcolo non risponde, riprovare più tardi"
        )

    response = app.test_client().get("/raise/external")

    assert response.status_code == 503
    assert response.get_json() == {
        "error": {
            "code": "EXTERNAL_SERVICE_ERROR",
            "message": "Il servizio di calcolo non risponde, riprovare più tardi",
            "fields": [],
        }
    }
    assert "pvgis" not in response.get_data(as_text=True)


def test_external_service_error_keeps_the_service_and_the_default_message():
    error = ExternalServiceError("maps")

    assert error.service == "maps"
    assert error.message == "Servizio esterno non disponibile, riprovare più tardi"
    assert error.fields == []


def test_external_service_error_keeps_service_and_message_when_copied():
    import copy
    import pickle

    error = ExternalServiceError(
        "pvgis", "Il servizio di calcolo non risponde, riprovare più tardi"
    )

    for clone in (copy.copy(error), pickle.loads(pickle.dumps(error))):
        assert clone.service == "pvgis"
        assert clone.message == "Il servizio di calcolo non risponde, riprovare più tardi"


def test_external_service_error_prints_its_message():
    error = ExternalServiceError(
        "pvgis", "Il servizio di calcolo non risponde, riprovare più tardi"
    )

    assert str(error) == "Il servizio di calcolo non risponde, riprovare più tardi"
    assert error.args == ("Il servizio di calcolo non risponde, riprovare più tardi",)


def test_conversation_blocked_error_body():
    blocked_until = datetime.datetime(2026, 12, 5, 9, 10, tzinfo=datetime.UTC)

    error = ConversationBlockedError(blocked_until)

    assert error.status == 409
    assert error.fields == []
    assert error.message == "Chat sospesa fino alle 10:10 per messaggi non consentiti"
    assert error.to_dict() == {
        "error": {
            "code": "CONVERSATION_BLOCKED",
            "message": "Chat sospesa fino alle 10:10 per messaggi non consentiti",
            "fields": [],
            "blocked_until": "2026-12-05T09:10:00+00:00",
        }
    }


def test_conversation_blocked_error_shows_the_italian_hour_in_summer_time():
    error = ConversationBlockedError(datetime.datetime(2026, 6, 5, 9, 10, tzinfo=datetime.UTC))

    assert error.message == "Chat sospesa fino alle 11:10 per messaggi non consentiti"
    assert error.to_dict()["error"]["blocked_until"] == "2026-06-05T09:10:00+00:00"


def test_conversation_blocked_error_through_flask():
    app = create_app(TestConfig)

    @app.route("/raise/blocked")
    def raise_blocked():
        raise ConversationBlockedError(datetime.datetime(2026, 12, 5, 9, 10, tzinfo=datetime.UTC))

    response = app.test_client().get("/raise/blocked")

    assert response.status_code == 409
    assert response.is_json
    assert response.get_json() == {
        "error": {
            "code": "CONVERSATION_BLOCKED",
            "message": "Chat sospesa fino alle 10:10 per messaggi non consentiti",
            "fields": [],
            "blocked_until": "2026-12-05T09:10:00+00:00",
        }
    }


def test_rate_limit_error_body():
    error = RateLimitError()

    assert error.status == 429
    assert error.to_dict() == {
        "error": {
            "code": "RATE_LIMITED",
            "message": "Hai fatto troppe domande nell'ultima ora, riprova più tardi",
            "fields": [],
        }
    }


def test_conversation_blocked_error_pickles():
    import copy
    import pickle

    blocked_until = datetime.datetime(2026, 12, 5, 9, 10, tzinfo=datetime.UTC)
    error = ConversationBlockedError(blocked_until)

    for clone in (copy.copy(error), pickle.loads(pickle.dumps(error))):
        assert clone.blocked_until == blocked_until
        assert clone.message == "Chat sospesa fino alle 10:10 per messaggi non consentiti"
        assert clone.to_dict() == error.to_dict()

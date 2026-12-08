"""Tests for the LLM connector: what it sends, what it gets back and what it refuses."""

import json
import logging
import traceback

import pytest
import requests

from errors import ExternalServiceError
from external import llm_client
from external.llm_client import LlmClient, redact_personal_data
from external.llm_client_interface import LlmClientInterface

LLM_URL = "http://llm.test/v1"
EMBEDDINGS_URL = "http://embeddings.test/v1"
DIM = 768

SETTINGS = {
    "LLM_BASE_URL": LLM_URL,
    "LLM_MODEL": "test-llm-model",
    "LLM_API_KEY": "test-key",
    "VALIDATOR_MODEL": "test-validator-model",
    "EMBEDDING_BASE_URL": EMBEDDINGS_URL,
    "EMBEDDING_MODEL": "test-embedding-model",
    "EMBEDDING_DIM": DIM,
    "EMBEDDING_QUERY_PREFIX": "",
    "EMBEDDING_DOCUMENT_PREFIX": "",
}
QUERY = "Qual è la scadenza del bando?"
CONTENTS = ["Primo contenuto del bando.", "Secondo contenuto del bando."]
SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}


@pytest.fixture
def llm():
    return LlmClient(SETTINGS)


def chat_answer(content):
    """The body of a chat answer whose first choice carries `content`."""
    return {"choices": [{"message": {"content": content}}]}


def embeddings_body(vectors):
    """The body of an embeddings answer with one vector per item of `vectors`, in index order."""
    return {"data": [{"index": index, "embedding": vector} for index, vector in enumerate(vectors)]}


def answer(mocker, body, status_code=200):
    """A mocked `requests` answer that decodes `body` from JSON."""
    response = mocker.Mock(status_code=status_code, url=f"{LLM_URL}/chat/completions")
    response.json.return_value = body
    return response


def broken_answer(mocker):
    """A mocked `requests` answer whose body is not JSON."""
    response = mocker.Mock(status_code=200, url=f"{LLM_URL}/chat/completions")
    response.json.side_effect = ValueError("not json")
    return response


def mocked_post(mocker, reply):
    """Patch `requests.post` to answer with `reply`: an answer, a list of them, or an exception."""
    if isinstance(reply, list):
        return mocker.patch("external.llm_client.requests.post", side_effect=reply)
    if isinstance(reply, Exception):
        return mocker.patch("external.llm_client.requests.post", side_effect=reply)
    return mocker.patch("external.llm_client.requests.post", return_value=reply)


def sent_url(post):
    """The URL of the last mocked call."""
    return post.call_args.args[0]


def sent_body(post):
    """The JSON body of the last mocked call."""
    return post.call_args.kwargs["json"]


def sent_messages(post):
    """The messages of the last mocked chat call."""
    return sent_body(post)["messages"]


def test_client_implements_the_interface(llm):
    assert isinstance(llm, LlmClientInterface)


def test_complete_sends_question_and_contents(llm, mocker):
    post = mocked_post(mocker, answer(mocker, chat_answer("  La scadenza è il 30/06/2026.  ")))

    answer_text = llm.complete(QUERY, CONTENTS)

    assert answer_text == "La scadenza è il 30/06/2026."
    post.assert_called_once()
    assert sent_url(post) == f"{LLM_URL}/chat/completions"
    assert post.call_args.kwargs["timeout"] == (5, 60)
    assert sent_body(post)["model"] == SETTINGS["LLM_MODEL"]
    assert sent_messages(post)[0] == {"role": "system", "content": llm_client.SYSTEM_PROMPT}
    assert sent_messages(post)[1]["role"] == "user"
    assert f"1. {CONTENTS[0]}" in sent_messages(post)[1]["content"]
    assert f"2. {CONTENTS[1]}" in sent_messages(post)[1]["content"]
    assert sent_messages(post)[1]["content"].endswith(f"Domanda: {QUERY}")


def test_complete_json_parses_response(llm, mocker):
    body = {"ok": True, "reason": "attinente"}
    mocked_post(mocker, answer(mocker, chat_answer(json.dumps(body))))

    result = llm.complete_json(
        "Sei un validatore.", "La domanda è valida?", schema=SCHEMA, max_tokens=64
    )

    assert result == body


def test_complete_json_sends_the_schema_and_max_tokens(llm, mocker):
    post = mocked_post(mocker, answer(mocker, chat_answer(json.dumps({"ok": True}))))

    llm.complete_json("Sei un validatore.", "La domanda è valida?", schema=SCHEMA, max_tokens=64)

    body = sent_body(post)
    assert sent_url(post) == f"{LLM_URL}/chat/completions"
    assert body["model"] == SETTINGS["LLM_MODEL"]
    assert body["messages"] == [
        {"role": "system", "content": "Sei un validatore."},
        {"role": "user", "content": "La domanda è valida?"},
    ]
    assert body["max_tokens"] == 64
    assert body["temperature"] == 0
    assert body["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "answer", "schema": SCHEMA, "strict": True},
    }


def test_complete_json_uses_the_given_model(llm, mocker):
    replies = [
        answer(mocker, chat_answer(json.dumps({"ok": True}))),
        answer(mocker, chat_answer(json.dumps({"ok": True}))),
    ]
    post = mocked_post(mocker, replies)

    llm.complete_json("s", "u", schema=SCHEMA, max_tokens=64, model="another-model")
    llm.complete_json("s", "u", schema=SCHEMA, max_tokens=64)

    assert [call.kwargs["json"]["model"] for call in post.call_args_list] == [
        "another-model",
        SETTINGS["LLM_MODEL"],
    ]


def test_complete_json_retries_once_on_malformed_json(llm, mocker):
    body = {"ok": True}
    post = mocked_post(
        mocker,
        [
            answer(mocker, chat_answer("this is not json")),
            answer(mocker, chat_answer(json.dumps(body))),
        ],
    )

    assert llm.complete_json("s", "u", schema=SCHEMA, max_tokens=64) == body
    assert post.call_count == 2
    assert post.call_args_list[0] == post.call_args_list[1]


def test_complete_json_fails_after_two_malformed_replies(llm, mocker):
    post = mocked_post(
        mocker,
        [
            answer(mocker, chat_answer("this is not json")),
            answer(mocker, chat_answer(json.dumps(["not", "an object"]))),
        ],
    )

    with pytest.raises(ExternalServiceError) as error:
        llm.complete_json("s", "u", schema=SCHEMA, max_tokens=64)

    assert error.value.service == "llm"
    assert post.call_count == 2


def test_complete_json_retries_a_json_that_is_not_an_object(llm, mocker):
    body = {"ok": True}
    post = mocked_post(
        mocker,
        [
            answer(mocker, chat_answer(json.dumps([1, 2]))),
            answer(mocker, chat_answer(json.dumps(body))),
        ],
    )

    assert llm.complete_json("s", "u", schema=SCHEMA, max_tokens=64) == body
    assert post.call_count == 2


def test_answer_without_content_raises_external_service_error(llm, mocker):
    mocked_post(mocker, answer(mocker, chat_answer(None)))

    with pytest.raises(ExternalServiceError) as error:
        llm.complete(QUERY, CONTENTS)

    assert error.value.service == "llm"
    assert error.value.status == 503
    assert error.value.code == "EXTERNAL_SERVICE_ERROR"


def test_answer_without_choices_raises_external_service_error(llm, mocker):
    mocked_post(mocker, answer(mocker, {"model": SETTINGS["LLM_MODEL"]}))

    with pytest.raises(ExternalServiceError):
        llm.complete(QUERY, CONTENTS)


def test_answer_that_is_not_json_raises_external_service_error(llm, mocker):
    mocked_post(mocker, broken_answer(mocker))

    with pytest.raises(ExternalServiceError):
        llm.complete(QUERY, CONTENTS)


def test_embed_returns_vectors_in_input_order(llm, mocker):
    vectors = [[0.5] * DIM, [0.25] * DIM, [0.0] * DIM]
    body = {
        "data": [
            {"index": 2, "embedding": vectors[2]},
            {"index": 0, "embedding": vectors[0]},
            {"index": 1, "embedding": vectors[1]},
        ]
    }
    post = mocked_post(mocker, answer(mocker, body))

    assert llm.embed(["uno", "due", "tre"], role="document") == vectors
    assert sent_url(post) == f"{EMBEDDINGS_URL}/embeddings"
    assert sent_body(post) == {
        "model": SETTINGS["EMBEDDING_MODEL"],
        "input": ["uno", "due", "tre"],
    }


def test_embed_rejects_wrong_dimension(llm, mocker):
    mocked_post(mocker, answer(mocker, embeddings_body([[0.5] * (DIM - 1)])))

    with pytest.raises(ExternalServiceError) as error:
        llm.embed(["uno"], role="query")

    assert error.value.service == "llm"


def test_embed_rejects_missing_vectors(llm, mocker):
    mocked_post(mocker, answer(mocker, embeddings_body([[0.5] * DIM])))

    with pytest.raises(ExternalServiceError):
        llm.embed(["uno", "due"], role="query")


def test_embedding_answer_without_data_raises_external_service_error(llm, mocker):
    mocked_post(mocker, answer(mocker, {"model": SETTINGS["EMBEDDING_MODEL"]}))

    with pytest.raises(ExternalServiceError):
        llm.embed(["uno"], role="query")


def test_embedding_answer_that_is_not_an_object_raises_external_service_error(llm, mocker):
    mocked_post(mocker, answer(mocker, [1, 2]))

    with pytest.raises(ExternalServiceError):
        llm.embed(["uno", "due"], role="query")


def test_embedding_answer_without_an_index_raises_external_service_error(llm, mocker):
    body = {"data": [{"index": 0, "embedding": [0.5] * DIM}, {"embedding": [0.5] * DIM}]}
    mocked_post(mocker, answer(mocker, body))

    with pytest.raises(ExternalServiceError):
        llm.embed(["uno", "due"], role="query")


@pytest.mark.parametrize(
    ("embedding_base", "expected"),
    [
        (EMBEDDINGS_URL, f"{EMBEDDINGS_URL}/embeddings"),
        (f"{EMBEDDINGS_URL}/", f"{EMBEDDINGS_URL}/embeddings"),
        (None, f"{LLM_URL}/embeddings"),
    ],
)
def test_embed_uses_embedding_base_url_or_falls_back(mocker, embedding_base, expected):
    client = LlmClient({**SETTINGS, "EMBEDDING_BASE_URL": embedding_base})
    post = mocked_post(mocker, answer(mocker, embeddings_body([[0.5] * DIM])))

    client.embed(["uno"], role="query")

    assert sent_url(post) == expected


@pytest.mark.parametrize(
    ("role", "titles", "expected"),
    [
        ("query", None, ["task: search result | query: quale bando?"]),
        ("document", ["Bando 213"], ["title: Bando 213 | text: quale bando?"]),
        ("document", None, ["title: none | text: quale bando?"]),
    ],
)
def test_embed_adds_query_and_document_prefixes(mocker, role, titles, expected):
    client = LlmClient(
        {
            **SETTINGS,
            "EMBEDDING_QUERY_PREFIX": "task: search result | query: ",
            "EMBEDDING_DOCUMENT_PREFIX": "title: {title} | text: ",
        }
    )
    post = mocked_post(mocker, answer(mocker, embeddings_body([[0.5] * DIM])))

    client.embed(["quale bando?"], role=role, titles=titles)

    assert sent_body(post)["input"] == expected


def test_embed_of_no_texts_makes_no_call(llm, mocker):
    post = mocked_post(mocker, answer(mocker, embeddings_body([])))

    assert llm.embed([], role="query") == []

    post.assert_not_called()


def test_timeout_raises_external_service_error(llm, mocker):
    mocked_post(mocker, requests.Timeout("read timed out"))

    with pytest.raises(ExternalServiceError) as error:
        llm.complete(QUERY, CONTENTS)

    assert error.value.service == "llm"
    assert error.value.status == 503
    assert error.value.code == "EXTERNAL_SERVICE_ERROR"


def test_http_error_raises_external_service_error_without_url(llm, mocker):
    mocked_post(mocker, answer(mocker, {"error": "overloaded"}, status_code=500))

    with pytest.raises(ExternalServiceError) as error:
        llm.complete(QUERY, CONTENTS)

    assert error.value.service == "llm"
    shown = traceback.TracebackException.from_exception(error.value)
    assert shown.__cause__ is None
    printed = "".join(shown.format_exception_only())
    assert "llm.test" not in printed
    assert "http" not in printed.lower()
    assert QUERY not in printed


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Scrivo per conto di mario.rossi@example.com per il bando",
            "Scrivo per conto di [EMAIL] per il bando",
        ),
        (
            "Il codice fiscale RSSMRA80A01H501U è di Mario Rossi",
            "Il codice fiscale [CODICE_FISCALE] è di Mario Rossi",
        ),
        ("IBAN IT60X0542211101000000123456", "IBAN [IBAN]"),
        ("IBAN IT60 X054 2211 1010 0000 0123 456", "IBAN [IBAN]"),
        ("Cellulare +39 333 123 4567", "Cellulare [TELEFONO]"),
        ("Telefono 081 1234567", "Telefono [TELEFONO]"),
    ],
)
def test_personal_data_is_redacted_before_sending(llm, mocker, text, expected):
    post = mocked_post(mocker, answer(mocker, chat_answer("ok")))

    llm.complete(text, [])

    assert sent_messages(post)[1]["content"].endswith(f"Domanda: {expected}")


def test_personal_data_is_redacted_in_the_prompt_of_a_json_answer(llm, mocker):
    post = mocked_post(mocker, answer(mocker, chat_answer(json.dumps({"ok": True}))))

    llm.complete_json(
        "Contatto: mario.rossi@example.com.",
        "IBAN IT60X0542211101000000123456",
        schema=SCHEMA,
        max_tokens=64,
    )

    assert sent_messages(post) == [
        {"role": "system", "content": "Contatto: [EMAIL]."},
        {"role": "user", "content": "IBAN [IBAN]"},
    ]


def test_personal_data_is_redacted_in_embedded_texts(llm, mocker):
    post = mocked_post(mocker, answer(mocker, embeddings_body([[0.5] * DIM])))

    llm.embed(["Il cittadino Mario Rossi, telefono 081 1234567"], role="document")

    assert sent_body(post)["input"] == ["Il cittadino Mario Rossi, telefono [TELEFONO]"]


def test_redaction_keeps_dates_amounts_and_act_numbers(llm, mocker):
    text = "Delibera 213/2025/R/efr del 30/12/2024, importo 1.500 euro, scadenza 03/2025"
    post = mocked_post(mocker, answer(mocker, chat_answer("ok")))

    llm.complete(text, [])

    assert sent_messages(post)[1]["content"].endswith(f"Domanda: {text}")
    assert redact_personal_data(text) == text


def test_no_authorization_header_without_key(mocker):
    client = LlmClient({**SETTINGS, "LLM_API_KEY": None})
    post = mocked_post(mocker, answer(mocker, chat_answer("ok")))

    client.complete(QUERY, CONTENTS)

    assert post.call_args.kwargs["headers"] == {}


def test_authorization_header_with_key(llm, mocker):
    post = mocked_post(mocker, answer(mocker, chat_answer("ok")))

    llm.complete(QUERY, CONTENTS)

    assert post.call_args.kwargs["headers"] == {"Authorization": "Bearer test-key"}


def test_request_text_is_never_logged(llm, mocker, caplog):
    mocked_post(mocker, broken_answer(mocker))
    caplog.set_level(logging.DEBUG)

    with pytest.raises(ExternalServiceError):
        llm.complete("marker-question-text", ["marker-content-text"])

    assert caplog.records
    assert "marker-question-text" not in caplog.text
    assert "marker-content-text" not in caplog.text
    assert "llm.test" not in caplog.text
    assert "http" not in caplog.text.lower()


def test_client_reads_flask_config_when_no_settings(app, mocker):
    with app.app_context():
        app.config["LLM_BASE_URL"] = "http://flask.test/v1"
        app.config["LLM_MODEL"] = "flask-model"
        app.config["EMBEDDING_MODEL"] = "flask-embedding-model"
        app.config["EMBEDDING_DIM"] = DIM
        post = mocked_post(mocker, answer(mocker, chat_answer("ok")))

        LlmClient().complete(QUERY, CONTENTS)

    assert sent_url(post) == "http://flask.test/v1/chat/completions"
    assert sent_body(post)["model"] == "flask-model"
    assert post.call_args.kwargs["headers"] == {}


def test_embed_asks_for_the_index_size_when_configured(mocker):
    llm = LlmClient({**SETTINGS, "EMBEDDING_SEND_DIMENSIONS": True})
    post = mocked_post(mocker, answer(mocker, embeddings_body([[0.5] * DIM])))

    assert llm.embed(["uno"], role="query") == [[0.5] * DIM]
    assert sent_body(post) == {
        "model": SETTINGS["EMBEDDING_MODEL"],
        "input": ["uno"],
        "dimensions": DIM,
    }

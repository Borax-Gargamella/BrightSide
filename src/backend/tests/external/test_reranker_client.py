"""Tests for the reranker connector: what it sends, what it gets back and what it refuses."""

import logging
import math
import traceback

import pytest
import requests

from errors import ExternalServiceError
from external.reranker_client import RerankerClient
from external.reranker_client_interface import RerankerClientInterface

RERANKER_URL = "http://reranker.test"

SETTINGS = {
    "RERANKER_BASE_URL": RERANKER_URL,
    "RERANKER_API_KEY": "test-key",
    "RERANKER_MODEL": "test-reranker-model",
}
QUERY = "Qual è la scadenza del bando?"
DOCUMENTS = ["Primo contenuto.", "Secondo contenuto.", "Terzo contenuto."]
MISSING = float("-inf")


@pytest.fixture
def reranker():
    return RerankerClient(SETTINGS)


def score_item(index, score):
    """One item of an answer: the score of the document with that index."""
    return {"index": index, "relevance_score": score}


def results_body(items):
    """The body of a Cohere, Jina or llama.cpp answer, which puts the scores in `items`."""
    return {"model": SETTINGS["RERANKER_MODEL"], "results": items}


def voyage_body(items):
    """The body of a Voyage answer, which puts the same items under `data`."""
    return {"model": SETTINGS["RERANKER_MODEL"], "data": items}


def answer(mocker, body, status_code=200):
    """A mocked `requests` answer that decodes `body` from JSON."""
    response = mocker.Mock(status_code=status_code, url=f"{RERANKER_URL}/rerank")
    response.json.return_value = body
    return response


def broken_answer(mocker):
    """A mocked `requests` answer whose body is not JSON."""
    response = mocker.Mock(status_code=200, url=f"{RERANKER_URL}/rerank")
    response.json.side_effect = ValueError("not json")
    return response


def timeout_reply(mocker):
    """The failure `requests` gives when the service answers too late."""
    return requests.Timeout("read timed out")


def connection_reply(mocker):
    """The failure `requests` gives when the service cannot be reached."""
    return requests.ConnectionError("connection refused")


def status_500_reply(mocker):
    """An answer with an error status."""
    return answer(mocker, {"error": "overloaded"}, status_code=500)


def mocked_post(mocker, reply):
    """Patch `requests.post` to answer with `reply`: an answer, or the exception it raises."""
    if isinstance(reply, Exception):
        return mocker.patch("external.reranker_client.requests.post", side_effect=reply)
    return mocker.patch("external.reranker_client.requests.post", return_value=reply)


def sent_url(post):
    """The URL of the last mocked call."""
    return post.call_args.args[0]


def sent_body(post):
    """The JSON body of the last mocked call."""
    return post.call_args.kwargs["json"]


def test_client_implements_the_interface(reranker):
    assert isinstance(reranker, RerankerClientInterface)
    assert reranker.is_configured() is True


def test_rerank_maps_results_by_index(reranker, mocker):
    body = results_body([score_item(2, 0.1), score_item(0, 0.9), score_item(1, 0.5)])
    post = mocked_post(mocker, answer(mocker, body))

    assert reranker.rerank(QUERY, DOCUMENTS) == [0.9, 0.5, 0.1]
    assert sent_url(post) == f"{RERANKER_URL}/rerank"
    assert post.call_args.kwargs["timeout"] == (5, 30)


def test_rerank_reads_voyage_data_field(reranker, mocker):
    body = voyage_body([score_item(1, 0.7), score_item(0, 0.2), score_item(2, 0.4)])
    mocked_post(mocker, answer(mocker, body))

    assert reranker.rerank(QUERY, DOCUMENTS) == [0.2, 0.7, 0.4]


def test_rerank_sends_model_query_documents_and_top_n(reranker, mocker):
    post = mocked_post(mocker, answer(mocker, results_body([score_item(0, 0.9)])))

    reranker.rerank(QUERY, DOCUMENTS, top_n=2)

    assert sent_body(post) == {
        "model": SETTINGS["RERANKER_MODEL"],
        "query": QUERY,
        "documents": DOCUMENTS,
        "top_n": 2,
    }
    assert post.call_args.kwargs["headers"] == {"Authorization": "Bearer test-key"}


def test_rerank_omits_top_n_when_not_given(reranker, mocker):
    post = mocked_post(mocker, answer(mocker, results_body([score_item(0, 0.9)])))

    reranker.rerank(QUERY, DOCUMENTS)

    assert sent_body(post) == {
        "model": SETTINGS["RERANKER_MODEL"],
        "query": QUERY,
        "documents": DOCUMENTS,
    }


def test_rerank_gives_minus_infinity_to_documents_left_out(reranker, mocker):
    body = results_body([score_item(0, 0.8), score_item(2, 0.4)])
    mocked_post(mocker, answer(mocker, body))

    scores = reranker.rerank(QUERY, DOCUMENTS, top_n=2)

    assert scores == [0.8, MISSING, 0.4]
    assert math.isinf(scores[1]) and scores[1] < 0


def test_rerank_of_no_documents_makes_no_call(reranker, mocker):
    post = mocked_post(mocker, answer(mocker, results_body([])))

    assert reranker.rerank(QUERY, []) == []

    post.assert_not_called()


def test_rerank_works_without_api_key(mocker):
    client = RerankerClient({**SETTINGS, "RERANKER_API_KEY": None})
    post = mocked_post(mocker, answer(mocker, results_body([score_item(0, 0.9)])))

    assert client.rerank(QUERY, DOCUMENTS) == [0.9, MISSING, MISSING]

    assert post.call_args.kwargs["headers"] == {}


def test_rerank_sends_the_key_when_present(reranker, mocker):
    post = mocked_post(mocker, answer(mocker, results_body([score_item(0, 0.9)])))

    reranker.rerank(QUERY, DOCUMENTS)

    assert post.call_args.kwargs["headers"] == {"Authorization": "Bearer test-key"}


@pytest.mark.parametrize(
    "body",
    [
        results_body([score_item(0, 0.9), score_item(3, 0.5)]),
        results_body([score_item(-1, 0.9)]),
        results_body([score_item(0, 0.9), score_item(0, 0.5)]),
        results_body([score_item("0", 0.9)]),
        results_body([{"relevance_score": 0.9}]),
        results_body([["index", 0]]),
        results_body([score_item(0, "0.9")]),
        voyage_body([score_item(0, None)]),
    ],
    ids=[
        "index-out-of-range",
        "negative-index",
        "duplicate-index",
        "index-not-a-number",
        "item-without-an-index",
        "item-not-an-object",
        "score-not-a-number",
        "score-none",
    ],
)
def test_rerank_rejects_bad_index(reranker, mocker, body):
    mocked_post(mocker, answer(mocker, body))

    with pytest.raises(ExternalServiceError) as error:
        reranker.rerank(QUERY, DOCUMENTS)

    assert error.value.service == "reranker"


@pytest.mark.parametrize(
    "body",
    [{"model": SETTINGS["RERANKER_MODEL"]}, [score_item(0, 0.9)], []],
    ids=["no-results-and-no-data", "answer-not-an-object", "empty-answer"],
)
def test_rerank_rejects_response_without_results(reranker, mocker, body):
    mocked_post(mocker, answer(mocker, body))

    with pytest.raises(ExternalServiceError) as error:
        reranker.rerank(QUERY, DOCUMENTS)

    assert error.value.service == "reranker"


@pytest.mark.parametrize(
    "reply",
    [timeout_reply, connection_reply, status_500_reply, broken_answer],
    ids=["timeout", "connection", "status-500", "not-json"],
)
def test_rerank_failure_raises_external_service_error(reranker, mocker, reply):
    mocked_post(mocker, reply(mocker))

    with pytest.raises(ExternalServiceError) as error:
        reranker.rerank(QUERY, DOCUMENTS)

    assert error.value.service == "reranker"
    assert error.value.status == 503
    assert error.value.code == "EXTERNAL_SERVICE_ERROR"


def test_error_message_has_no_url(reranker, mocker):
    mocked_post(mocker, broken_answer(mocker))

    with pytest.raises(ExternalServiceError) as error:
        reranker.rerank(QUERY, DOCUMENTS)

    shown = traceback.TracebackException.from_exception(error.value)
    assert shown.__cause__ is None
    printed = "".join(shown.format_exception_only())
    assert "reranker.test" not in printed
    assert "http" not in printed.lower()
    assert QUERY not in printed


def test_rerank_never_logs_texts_or_url(reranker, mocker, caplog):
    mocked_post(mocker, broken_answer(mocker))
    caplog.set_level(logging.DEBUG)

    with pytest.raises(ExternalServiceError):
        reranker.rerank("marker-question-text", ["marker-document-text"])

    assert caplog.records
    assert "marker-question-text" not in caplog.text
    assert "marker-document-text" not in caplog.text
    assert "reranker.test" not in caplog.text
    assert "http" not in caplog.text.lower()


def test_reranker_not_configured(mocker):
    client = RerankerClient({**SETTINGS, "RERANKER_BASE_URL": None})
    post = mocked_post(mocker, answer(mocker, results_body([score_item(0, 0.9)])))

    assert client.is_configured() is False
    with pytest.raises(ExternalServiceError) as error:
        client.rerank(QUERY, DOCUMENTS)

    assert error.value.service == "reranker"
    post.assert_not_called()


def test_client_reads_flask_config_when_no_settings(app, mocker):
    with app.app_context():
        app.config["RERANKER_BASE_URL"] = "http://flask.test"
        app.config["RERANKER_MODEL"] = "flask-model"
        post = mocked_post(mocker, answer(mocker, results_body([score_item(0, 0.9)])))

        RerankerClient().rerank(QUERY, DOCUMENTS)

    assert sent_url(post) == "http://flask.test/rerank"
    assert sent_body(post)["model"] == "flask-model"
    assert post.call_args.kwargs["headers"] == {}

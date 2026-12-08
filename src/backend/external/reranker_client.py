"""Reranker connector: the relevance scores of the knowledge base documents (`RNF_IN_4`).

Cohere, Jina and a local llama.cpp server answer with a `results` list and Voyage with a
`data` one, so both shapes are read (`docs/conventions.md` section 1.2). Nothing is redacted
here: the documents are knowledge base texts and the question has already been redacted by the
caller (`RNF_LE_5`). Neither of them, nor the URL of the call, ever reaches the logs. Every
failure of the service becomes an `ExternalServiceError` (4.1).
"""

import logging
from collections.abc import Mapping

import requests
from flask import current_app

from errors import ExternalServiceError
from external.reranker_client_interface import RerankerClientInterface

logger = logging.getLogger(__name__)

SERVICE_NAME = "reranker"
"""Value of `ExternalServiceError.service` for this connector."""

CONNECT_TIMEOUT_SECONDS = 5
"""Seconds to wait for the connection to the service."""

READ_TIMEOUT_SECONDS = 30
"""Seconds to wait for each read: a reranker scores every document before answering."""

TIMEOUT_SECONDS = (CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS)
"""The two timeouts given to every `requests` call of this connector."""

RERANK_PATH = "/rerank"
"""Path of the rerank endpoint of an OpenAI-compatible server."""

RESULT_KEYS = ("results", "data")
"""Keys the answer can hold the scores in: `results`, or `data` for Voyage."""

INDEX_KEY = "index"
"""Key of the number of the document an item of the answer scores."""

SCORE_KEY = "relevance_score"
"""Key of the score of that document."""

MISSING_SCORE = float("-inf")
"""Score of a document the answer left out, which is what `top_n` can do."""


class RerankerClient(RerankerClientInterface):
    """Reranker connector that calls the `rerank` endpoint of the configured service."""

    def __init__(self, settings: Mapping[str, object] | None = None) -> None:
        """Build the connector.

        Args:
            settings: The configuration the connector reads, `flask.current_app.config` when
                None: `RERANKER_BASE_URL`, `RERANKER_API_KEY` and `RERANKER_MODEL`
                (`.env.example`). The key is optional, a local server has none.
        """
        self._settings = current_app.config if settings is None else settings

    def rerank(self, query: str, documents: list[str], top_n: int | None = None) -> list[float]:
        """Return one relevance score per document, in the order of the documents given.

        Args:
            query: The question the documents were retrieved for.
            documents: The knowledge base texts to score, in the order they must come back in.
            top_n: How many documents the service should keep, the whole list when None.

        Returns:
            One score per document of `documents`, in the order of `documents`; the documents
            the service left out get `MISSING_SCORE`. An empty list asks nothing and gets an
            empty list, with no call made.

        Raises:
            ExternalServiceError: The connector has no service to call, or the service fails,
                does not answer in time, answers with an error status, or answers with an
                index it was not given or with a score that is not a number.
        """
        if not documents:
            return []
        if not self.is_configured():
            raise self._failed()
        return self._scores(self._ask(query, list(documents), top_n), len(documents))

    def is_configured(self) -> bool:
        """Return whether the connector has a service to call.

        Returns:
            True when `RERANKER_BASE_URL` is set; the caller of this optional connector keeps
            the order it already has when it is not.
        """
        return bool(self._setting("RERANKER_BASE_URL"))

    def _ask(self, query: str, documents: list[str], top_n: int | None) -> object:
        """Ask the service to score `documents`, and return the JSON of the answer.

        Args:
            query: The question the documents were retrieved for.
            documents: The texts to score, the list the caller gave, copied.
            top_n: How many documents the service should keep, not sent when None.

        Returns:
            The answer decoded from the JSON of the response.

        Raises:
            ExternalServiceError: The call fails, the answer has an error status, or its body
                is not JSON.
        """
        body = {"model": self._setting("RERANKER_MODEL"), "query": query, "documents": documents}
        if top_n is not None:
            body["top_n"] = top_n
        return self._post(self._rerank_url(), body)

    def _scores(self, answer: object, count: int) -> list[float]:
        """Return the score of every document asked for, in the order they were given.

        Args:
            answer: The JSON answer of the rerank endpoint.
            count: How many documents were sent, the length of the list returned.

        Returns:
            One score per document, `MISSING_SCORE` for the ones the answer left out.

        Raises:
            ExternalServiceError: The answer has no list of scores, an item has no index or no
                score to read, or gives the same index twice.
        """
        scores = [MISSING_SCORE] * count
        seen: set[int] = set()
        for item in self._results(answer):
            index, score = self._index_and_score(item)
            if not 0 <= index < count or index in seen:
                raise self._failed()
            seen.add(index)
            scores[index] = score
        return scores

    def _results(self, answer: object) -> list:
        """Return the list of scores of an answer, under `results` or under `data`.

        Args:
            answer: The JSON answer of the rerank endpoint.

        Returns:
            The scores the service gave back, each with the index of the document it belongs to.

        Raises:
            ExternalServiceError: The answer has no list of scores under either key.
        """
        for key in RESULT_KEYS:
            found = answer.get(key) if isinstance(answer, dict) else None
            if isinstance(found, list):
                return found
        raise self._failed()

    def _index_and_score(self, item: object) -> tuple[int, float]:
        """Return the index and the score of one item of the answer.

        Args:
            item: One item of the `results`, or `data`, list of the answer.

        Returns:
            The number of the document the item scores, and its score.

        Raises:
            ExternalServiceError: The item is not an object, misses one of the two keys, or
                holds a score that is not a number.
        """
        try:
            index, score = item[INDEX_KEY], item[SCORE_KEY]
        except (KeyError, TypeError):
            raise self._failed() from None
        if not isinstance(index, int) or not isinstance(score, int | float):
            raise self._failed()
        return index, float(score)

    def _setting(self, name: str) -> str:
        """Return a setting as the text the services get, empty when it is not set."""
        value = self._settings.get(name)
        return "" if value is None else str(value)

    def _headers(self) -> dict:
        """Return the headers of a call: the key of the provider, when there is one."""
        key = self._setting("RERANKER_API_KEY")
        return {"Authorization": f"Bearer {key}"} if key else {}

    def _rerank_url(self) -> str:
        """Return the rerank endpoint of the configured base, without a trailing slash."""
        return f"{self._setting('RERANKER_BASE_URL').rstrip('/')}{RERANK_PATH}"

    def _post(self, url: str, body: dict) -> object:
        """Send `body` to `url` and return the JSON of the answer.

        Args:
            url: The full URL of the endpoint, base included.
            body: The JSON body of the request.

        Returns:
            The answer decoded from the JSON of the response.

        Raises:
            ExternalServiceError: The call fails, the answer has an error status, or its body
                is not JSON.
        """
        try:
            response = requests.post(
                url, json=body, headers=self._headers(), timeout=TIMEOUT_SECONDS
            )
        except requests.RequestException:
            raise self._failed() from None
        if response.status_code >= 400:
            raise self._failed()
        try:
            return response.json()
        except ValueError:
            raise self._failed() from None

    def _failed(self) -> ExternalServiceError:
        """Log the failure without any detail and return the error the caller must raise."""
        logger.warning("reranker call failed")
        return ExternalServiceError(SERVICE_NAME)

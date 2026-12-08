"""LLM connector: answers, JSON answers and embeddings (`UC_AI_1`, `RNF_IN_4`).

OpenAI-compatible endpoints, the provider chosen with `LLM_BASE_URL` and `EMBEDDING_BASE_URL`
(`docs/conventions.md` section 1.2). Neither what is sent to the model nor the URL of the call
ever reaches the logs, and what leaves is redacted: the texts can hold personal data
(`RNF_LE_5`). Every failure of the service becomes an `ExternalServiceError` (4.1).
"""

import json
import logging
import re
from collections.abc import Mapping
from typing import Literal

import requests
from flask import current_app

from errors import ExternalServiceError
from external.llm_client_interface import LlmClientInterface

logger = logging.getLogger(__name__)

SERVICE_NAME = "llm"
"""Value of `ExternalServiceError.service` for this connector."""

CONNECT_TIMEOUT_SECONDS = 5
"""Seconds to wait for the connection to the service."""

READ_TIMEOUT_SECONDS = 60
"""Seconds to wait for each read: a generated answer takes longer than a short one."""

TIMEOUT_SECONDS = (CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS)
"""The two timeouts given to every `requests` call of this connector."""

CHAT_PATH = "/chat/completions"
"""Path of the chat endpoint of an OpenAI-compatible server."""

EMBEDDINGS_PATH = "/embeddings"
"""Path of the embeddings endpoint of an OpenAI-compatible server."""

JSON_ATTEMPTS = 2
"""How many times a JSON answer is asked for: the first call and its single retry."""

NO_TITLE = "none"
"""Title the document prefix uses when a text has no title of its own."""

SYSTEM_PROMPT = "Rispondi solo in italiano e solo con i contenuti che ti vengono dati."
"""Fixed system message of `complete` (UC_AI_1: the answer comes from the knowledge base)."""

QUESTION_LABEL = "Domanda"
"""Label the user message of `complete` puts before the question."""

REDACTIONS = (
    (re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9-]+\.[A-Z]{2,}", re.IGNORECASE), "[EMAIL]"),
    (
        re.compile(
            r"(?<![0-9A-Z])[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z](?![0-9A-Z])", re.IGNORECASE
        ),
        "[CODICE_FISCALE]",
    ),
    (
        re.compile(
            r"(?<![0-9A-Z])IT\d{2}[A-Z]\d{10}[0-9A-Z]{12}(?![0-9A-Z])"
            r"|(?<![0-9A-Z])IT\d{2}[ ]?[A-Z]\d{3}(?:[ ]?\d{4}){4}[ ]?[0-9A-Z]{3}(?![0-9A-Z])",
            re.IGNORECASE,
        ),
        "[IBAN]",
    ),
    (
        re.compile(r"(?<![0-9A-Z])(?:\+39[ .-]?)?[03]\d(?:[ .-]?\d){7,9}(?![0-9A-Z])"),
        "[TELEFONO]",
    ),
)
"""Personal data redacted before anything leaves (`RNF_LE_5`), in the order they are replaced.

Dates (`30/12/2024`), amounts (`1.500 euro`) and act numbers (`213/2025/R/efr`) keep their
shape: none of the patterns matches them. The phone number needs nine to eleven digits starting
with 3 or 0, with the optional `+39` in front, because the Italian numbers look like that.
"""


def redact_personal_data(text: str) -> str:
    """Return the text with the personal data replaced by their placeholder (`RNF_LE_5`).

    Args:
        text: The text about to be sent to the model.

    Returns:
        The same text, with e-mail addresses, Italian fiscal codes, IBAN and Italian phone
        numbers replaced by `[EMAIL]`, `[CODICE_FISCALE]`, `[IBAN]` and `[TELEFONO]`.
    """
    for pattern, placeholder in REDACTIONS:
        text = pattern.sub(placeholder, text)
    return text


class LlmClient(LlmClientInterface):
    """LLM connector that calls the `chat/completions` and `embeddings` endpoints."""

    def __init__(self, settings: Mapping[str, object] | None = None) -> None:
        """Build the connector.

        Args:
            settings: The configuration the connector reads, `flask.current_app.config` when
                None: `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `VALIDATOR_MODEL`,
                `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`,
                `EMBEDDING_SEND_DIMENSIONS`,
                `EMBEDDING_QUERY_PREFIX` and `EMBEDDING_DOCUMENT_PREFIX` (`.env.example`).
                `VALIDATOR_MODEL` is only read here, the callers pass it to `complete_json`.
        """
        self._settings = current_app.config if settings is None else settings
        self.validator_model = self._setting("VALIDATOR_MODEL")

    def complete(self, question: str, contents: list[str]) -> str:
        """Answer a question using only the contents given with it.

        Args:
            question: The question, in Italian.
            contents: The knowledge base contents the answer must come from.

        Returns:
            The answer of the model, without the spaces at its edges.

        Raises:
            ExternalServiceError: The service fails, does not answer in time, answers with an
                error status, or answers without a message.
        """
        body = {
            "model": self._setting("LLM_MODEL"),
            "messages": [
                {"role": "system", "content": redact_personal_data(SYSTEM_PROMPT)},
                {"role": "user", "content": self._numbered_message(contents, question)},
            ],
        }
        return self._content(self._post(self._chat_url(), body)).strip()

    def complete_json(
        self, system: str, user: str, *, schema: dict, max_tokens: int, model: str | None = None
    ) -> dict:
        """Ask for an answer shaped as the JSON schema given, retrying once when it is not one.

        Args:
            system: The system message, in Italian.
            user: The user message.
            schema: The JSON schema the answer must follow.
            max_tokens: The largest answer the model may write.
            model: The model to ask, `LLM_MODEL` when None.

        Returns:
            The answer, decoded from the JSON object the model wrote.

        Raises:
            ExternalServiceError: The service fails, does not answer in time, or answers twice
                with something that is not a JSON object.
        """
        body = {
            "model": model or self._setting("LLM_MODEL"),
            "messages": [
                {"role": "system", "content": redact_personal_data(system)},
                {"role": "user", "content": redact_personal_data(user)},
            ],
            "max_tokens": max_tokens,
            "temperature": 0,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": schema, "strict": True},
            },
        }
        for _ in range(JSON_ATTEMPTS):
            answer = self._post(self._chat_url(), body)
            parsed = self._json_object(self._content(answer))
            if parsed is not None:
                return parsed
        raise self._failed()

    def embed(
        self,
        texts: list[str],
        *,
        role: Literal["query", "document"],
        titles: list[str] | None = None,
    ) -> list[list[float]]:
        """Return the embedding vector of every text, in the order of the texts.

        Args:
            texts: The texts to embed; an empty list asks nothing and gets an empty list.
            role: "query" for a question, "document" for a knowledge base content: the role
                chooses the prefix the embedding model expects.
            titles: The title of each document, in the order of `texts`; the document prefix
                uses it, and takes "none" when a text has none.

        Returns:
            One vector per text, in the order of `texts`.

        Raises:
            ExternalServiceError: The service fails, does not answer in time, gives back fewer
                vectors than the texts, or vectors of another size than `EMBEDDING_DIM`.
        """
        if not texts:
            return []
        prefix = (
            self._setting("EMBEDDING_QUERY_PREFIX")
            if role == "query"
            else self._setting("EMBEDDING_DOCUMENT_PREFIX")
        )
        body = {
            "model": self._setting("EMBEDDING_MODEL"),
            "input": [
                self._prefixed(prefix, text, titles[index] if titles else None)
                for index, text in enumerate(texts)
            ],
        }
        if self._settings.get("EMBEDDING_SEND_DIMENSIONS"):
            body["dimensions"] = self._settings.get("EMBEDDING_DIM")
        data = self._data(self._post(self._embeddings_url(), body))
        if len(data) != len(texts):
            raise self._failed()
        vectors = [item["embedding"] for item in self._by_index(data)]
        if any(len(vector) != self._settings.get("EMBEDDING_DIM") for vector in vectors):
            raise self._failed()
        return vectors

    def _setting(self, name: str) -> str:
        """Return a setting as the text the services get, empty when it is not set."""
        value = self._settings.get(name)
        return "" if value is None else str(value)

    def _headers(self) -> dict:
        """Return the headers of a call: the key of the provider, when there is one."""
        key = self._setting("LLM_API_KEY")
        return {"Authorization": f"Bearer {key}"} if key else {}

    def _chat_url(self) -> str:
        """Return the chat endpoint of the configured base, without a trailing slash."""
        return f"{self._setting('LLM_BASE_URL').rstrip('/')}{CHAT_PATH}"

    def _embeddings_url(self) -> str:
        """Return the embeddings endpoint: the embedding base, the LLM one when it is empty."""
        base = self._setting("EMBEDDING_BASE_URL") or self._setting("LLM_BASE_URL")
        return f"{base.rstrip('/')}{EMBEDDINGS_PATH}"

    def _numbered_message(self, contents: list[str], question: str) -> str:
        """Return the user message of `complete`: the contents numbered, then the question."""
        listed = "\n".join(
            f"{number}. {redact_personal_data(content)}"
            for number, content in enumerate(contents, start=1)
        )
        return f"{listed}\n\n{QUESTION_LABEL}: {redact_personal_data(question)}"

    def _prefixed(self, prefix: str, text: str, title: str | None) -> str:
        """Return the text as it is sent to the embeddings endpoint, prefix included."""
        head = prefix.replace("{title}", redact_personal_data(title or NO_TITLE))
        return f"{head}{redact_personal_data(text)}"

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

    def _content(self, answer: object) -> str:
        """Return the text of the first choice of a chat answer.

        Args:
            answer: The JSON answer of the chat endpoint.

        Returns:
            The text the model wrote.

        Raises:
            ExternalServiceError: The answer has no choices, or no text in its first one.
        """
        try:
            content = answer["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise self._failed() from None
        if not isinstance(content, str):
            raise self._failed()
        return content

    def _json_object(self, content: str) -> dict | None:
        """Return the JSON object written in `content`, None when it is not one."""
        try:
            parsed = json.loads(content)
        except ValueError:
            return None
        return parsed if isinstance(parsed, dict) else None

    def _data(self, answer: object) -> list:
        """Return the `data` list of an embeddings answer.

        Args:
            answer: The JSON answer of the embeddings endpoint.

        Returns:
            The vectors the service gave back, each with the index of its text.

        Raises:
            ExternalServiceError: The answer has no `data` list.
        """
        data = answer.get("data") if isinstance(answer, dict) else None
        if not isinstance(data, list):
            raise self._failed()
        return data

    def _by_index(self, data: list) -> list:
        """Return the vectors of an answer in the order of the texts they belong to.

        Args:
            data: The `data` list of the answer.

        Returns:
            The same items, sorted by their `index`.

        Raises:
            ExternalServiceError: An item has no index to sort it by.
        """
        try:
            return sorted(data, key=lambda item: item["index"])
        except (KeyError, TypeError):
            raise self._failed() from None

    def _failed(self) -> ExternalServiceError:
        """Log the failure without any detail and return the error the caller must raise."""
        logger.warning("llm call failed")
        return ExternalServiceError(SERVICE_NAME)

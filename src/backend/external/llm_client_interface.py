"""Interface of the LLM connector (`docs/conventions.md` section 1.2, `RNF_IN_4`)."""

from abc import ABC, abstractmethod
from typing import Literal


class LlmClientInterface(ABC):
    """Answers, JSON answers and embeddings from the language model (`UC_AI_1`, `RNF_LE_5`)."""

    @abstractmethod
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

    @abstractmethod
    def complete_json(
        self, system: str, user: str, *, schema: dict, max_tokens: int, model: str | None = None
    ) -> dict:
        """Ask for an answer shaped as the JSON schema given.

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

    @abstractmethod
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

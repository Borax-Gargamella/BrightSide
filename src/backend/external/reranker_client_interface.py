"""Interface of the reranker connector (`docs/conventions.md` section 1.2, `RNF_IN_4`)."""

from abc import ABC, abstractmethod


class RerankerClientInterface(ABC):
    """Relevance scores for the knowledge base documents, from the reranker service."""

    @abstractmethod
    def rerank(self, query: str, documents: list[str], top_n: int | None = None) -> list[float]:
        """Return one relevance score per document, in the order of the documents given.

        Args:
            query: The question the documents were retrieved for.
            documents: The knowledge base texts to score, in the order they must come back in.
            top_n: How many documents the service should keep, the whole list when None.

        Returns:
            One score per document of `documents`, in the order of `documents`; the documents
            the service left out because of `top_n` get `float("-inf")`.

        Raises:
            ExternalServiceError: The service fails, does not answer in time, answers with an
                error status, or answers with an index it was not given or with a score that is
                not a number.
        """

    @abstractmethod
    def is_configured(self) -> bool:
        """Return whether the connector has a service to call.

        Returns:
            True when `RERANKER_BASE_URL` is set; the caller of this optional connector keeps
            the order it already has when it is not.
        """

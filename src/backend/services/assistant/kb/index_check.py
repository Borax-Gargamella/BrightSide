"""The check that the index in force was built with the embedding settings in use.

The index of the knowledge base is written once, by `flask kb build`, and the row it leaves in
`index_build` says which model and which dimension its vectors have. If the configuration later
points to another model, or to another dimension, a question would be compared with vectors of
another space: the answers would be wrong with nothing saying so. The assistant runs this check
before searching, and a refusal raises `ExternalServiceError`, so the citizen is told that the
service is not available while the rest of the application keeps working.
"""

from __future__ import annotations

import logging

from dao.assistant_dao_interface import AssistantDAOInterface
from errors import ExternalServiceError
from models.index_build import IndexBuild

INDEX_SERVICE = "knowledge_base_index"
"""The name the error carries when the index cannot answer with the settings in use."""

REBUILD_COMMAND = "flask kb build"
"""The command that rebuilds the index with the model and the dimension of the configuration."""

logger = logging.getLogger(__name__)


def check_index(
    dao: AssistantDAOInterface, embedding_model: str | None, embedding_dim: int
) -> IndexBuild:
    """Return the build of the index in force, the one the settings in use can search.

    Args:
        dao: The DAO to read the last build of the index from.
        embedding_model: The embedding model the application is configured with; empty or None
            when it is not configured.
        embedding_dim: The dimension of the embeddings the application is configured with.

    Returns:
        IndexBuild: The row of the last build written, the one the search must use.

    Raises:
        ExternalServiceError: No build was written, the embedding model is not configured, or the
            last build used another model or another dimension. The log says which one, and says
            to rebuild the index.
    """
    build = dao.get_latest_index_build()
    if build is None:
        logger.error("The knowledge base has no index yet: run `%s`.", REBUILD_COMMAND)
        raise ExternalServiceError(INDEX_SERVICE)
    if not embedding_model:
        logger.error(
            "The embedding model is not configured, the knowledge base index cannot be searched: "
            "set it or rebuild the index with `%s`.",
            REBUILD_COMMAND,
        )
        raise ExternalServiceError(INDEX_SERVICE)
    if build.embedding_model != embedding_model or build.embedding_dim != embedding_dim:
        logger.error(
            "The knowledge base index was built with model %s at %s dimensions, the configuration "
            "uses model %s at %s dimensions: rebuild the index with `%s`.",
            build.embedding_model,
            build.embedding_dim,
            embedding_model,
            embedding_dim,
            REBUILD_COMMAND,
        )
        raise ExternalServiceError(INDEX_SERVICE)
    return build

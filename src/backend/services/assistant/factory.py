"""Build the assistant service with the connectors and the settings of the deployment.

Everything the service is built from comes together here: the connectors read the configuration of
the application, the data access takes the session of the application, and the two models the
answer is asked through are built one per component, each with the model its own setting names.
The controller asks for the service and gets one that is ready to answer; the tests build it with
their own pieces instead.
"""

import logging
from collections.abc import Mapping

from flask import current_app

from dao.assistant_dao import AssistantDAO
from errors import ExternalServiceError
from external.llm_client import LlmClient
from external.reranker_client import RerankerClient
from services.assistant.answer_generator import AnswerGenerator, load_source_notes
from services.assistant.assistant_support_service import AssistantSettings, AssistantSupportService
from services.assistant.content_retriever import ContentRetriever
from services.assistant.question_classifier import QuestionClassifier
from services.assistant.question_validator import QuestionValidator

LOGGER = logging.getLogger(__name__)
"""The logger of the build, the one that says which setting is missing."""


def build_assistant_service(
    config: Mapping | None = None, dao: AssistantDAO | None = None
) -> AssistantSupportService:
    """The assistant service, built with the pieces the configuration names.

    Args:
        config: The configuration to read, `current_app.config` when None.
        dao: The data access of the assistant, the one of the application when None.

    Returns:
        AssistantSupportService: The service, with the validator, the classifier, the retrieval
            and the generator the deployment was configured for.

    Raises:
        ExternalServiceError: `SECRET_KEY` is not set, the secret the conversations are found by.
    """
    config = current_app.config if config is None else config
    secret_key = config.get("SECRET_KEY")
    if not secret_key:
        LOGGER.error("the assistant has no SECRET_KEY, set it in the environment of the deployment")
        raise ExternalServiceError("config")
    dao = dao or AssistantDAO()
    settings = AssistantSettings(
        secret_key=secret_key,
        block_minutes=config["ASSISTANT_BLOCK_MINUTES"],
        max_exchanges=config["ASSISTANT_MAX_EXCHANGES"],
        rate_limit_per_hour=config["ASSISTANT_RATE_LIMIT_PER_HOUR"],
        timeout_seconds=config["ASSISTANT_TIMEOUT_SECONDS"],
    )
    return AssistantSupportService(
        dao,
        QuestionValidator(),
        QuestionClassifier(LlmClient(config), model=config["VALIDATOR_MODEL"]),
        ContentRetriever(
            dao,
            LlmClient(config),
            RerankerClient(config),
            threshold=config["ASSISTANT_RELEVANCE_THRESHOLD"],
        ),
        AnswerGenerator(
            LlmClient(config),
            notes=load_source_notes(),
            model=config["LLM_MODEL"],
            max_evidence=config["ASSISTANT_ANSWER_EVIDENCE"],
        ),
        settings,
    )

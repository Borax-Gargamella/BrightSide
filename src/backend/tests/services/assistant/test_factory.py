"""The service built with the pieces the configuration names, the DAO being the one it is given."""

import logging

import pytest

from config import TestConfig
from errors import ExternalServiceError
from models.static_faq import StaticFaq
from services.assistant.answer_generator import load_source_notes
from services.assistant.assistant_support_service import AssistantSettings, AssistantSupportService
from services.assistant.factory import build_assistant_service
from tests.services.assistant.fakes import SearchlessDao

CONFIG = {
    "SECRET_KEY": "test-secret-key",
    "LLM_MODEL": "answer-model",
    "VALIDATOR_MODEL": "validator-model",
    "ASSISTANT_RELEVANCE_THRESHOLD": 0.35,
    "ASSISTANT_BLOCK_MINUTES": 15,
    "ASSISTANT_MAX_EXCHANGES": 60,
    "ASSISTANT_RATE_LIMIT_PER_HOUR": 12,
    "ASSISTANT_TIMEOUT_SECONDS": 4.5,
    "ASSISTANT_V2_EVIDENCE": 3,
    "ASSISTANT_ANSWER_EVIDENCE": 7,
}
"""A configuration of its own, every value being different from the default it reads."""

FAQS = [
    StaticFaq(id=1, question="Come funziona lo scambio sul posto?", answer="Così."),
    StaticFaq(id=2, question="Da dove comincio?", answer="Dalla scheda dell'immobile."),
]
"""The two static FAQs the fake data access answers with, the ones the classifier is given."""


class FakeDao(SearchlessDao):
    """The data access of the tests: it only knows the two static FAQs above."""

    def replace_index(self, nodes, sections, contents, build):
        raise NotImplementedError

    def get_latest_index_build(self):
        raise NotImplementedError

    def list_static_faqs(self) -> list[StaticFaq]:
        return list(FAQS)


def test_build_assistant_service_uses_the_config_it_is_given():
    dao = FakeDao()

    service = build_assistant_service(CONFIG, dao)

    assert isinstance(service, AssistantSupportService)
    assert service._dao is dao
    assert service._settings == AssistantSettings(
        secret_key="test-secret-key",
        block_minutes=15,
        max_exchanges=60,
        rate_limit_per_hour=12,
        timeout_seconds=4.5,
    )


def test_build_assistant_service_gives_the_classifier_the_model():
    service = build_assistant_service(CONFIG, FakeDao())

    assert service._classifier._model == "validator-model"
    assert service._classifier._llm._settings is CONFIG


def test_build_assistant_service_gives_the_retriever_the_dao_and_the_threshold():
    dao = FakeDao()

    service = build_assistant_service(CONFIG, dao)

    assert service._retriever._dao is dao
    assert service._retriever._threshold == pytest.approx(0.35)
    assert service._retriever._llm._settings is CONFIG
    assert service._retriever._reranker._settings is CONFIG


def test_build_assistant_service_gives_the_generator_the_model_and_the_notes():
    service = build_assistant_service(CONFIG, FakeDao())

    assert service._generator._llm._settings is CONFIG
    assert service._generator._model == "answer-model"
    assert service._generator._max_evidence == 7
    assert service._generator._notes == load_source_notes()
    assert all(faq.question not in service._generator._system for faq in FAQS)


def test_build_assistant_service_takes_the_config_of_the_application_when_none_is_given(app):
    dao = FakeDao()

    with app.app_context():
        service = build_assistant_service(dao=dao)

    assert service._settings == AssistantSettings(
        secret_key=TestConfig.SECRET_KEY,
        block_minutes=TestConfig.ASSISTANT_BLOCK_MINUTES,
        max_exchanges=TestConfig.ASSISTANT_MAX_EXCHANGES,
        rate_limit_per_hour=TestConfig.ASSISTANT_RATE_LIMIT_PER_HOUR,
        timeout_seconds=TestConfig.ASSISTANT_TIMEOUT_SECONDS,
    )
    assert service._dao is dao


@pytest.mark.parametrize("secret", [None, ""])
def test_build_assistant_service_needs_the_secret_key(caplog, secret):
    caplog.set_level(logging.ERROR)

    with pytest.raises(ExternalServiceError) as error:
        build_assistant_service({**CONFIG, "SECRET_KEY": secret}, FakeDao())

    assert error.value.service == "config"
    assert any("SECRET_KEY" in record.getMessage() for record in caplog.records)

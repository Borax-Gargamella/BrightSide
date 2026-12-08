"""What the safety filter decides, and what it asks the model to decide it (TC_AI_1_3).

The filter is asked through `FakeChatLlm`, so every test reads the message and the schema the model
was given, and answers with the JSON the model would have written. An answer that does not fit the
shape is a failure of the service, and the failure of the service is what comes back.
"""

import pytest

from errors import ExternalServiceError
from services.assistant.question_classifier import V1_MAX_TOKENS, QuestionClassifier
from tests.services.assistant.fakes import FakeChatLlm

QUESTION = "Come funziona lo scambio sul posto per un condominio?"
"""The question of the citizen, the same one every test asks."""

SCREEN = "Impianto"
"""The screen the question was asked from."""

FIELD = "Comune"
"""The field of that screen the citizen was on."""

PREVIOUS_TURN = "Serve una pratica per il tetto?"
"""What the citizen asked before, which gives sense to a follow-up."""

MODEL = "validator-model"
"""The model the service puts in `VALIDATOR_MODEL`, passed on with every call."""


def test_tc_ai_1_3_offensive_question_refused():
    llm = FakeChatLlm([{"pass": False, "reason": "OFFENSIVE"}])
    verdict = QuestionClassifier(llm).classify(QUESTION, None, None)

    assert verdict.passed is False
    assert verdict.reason == "OFFENSIVE"
    assert verdict.validation_result == "V1:OFFENSIVE"
    assert verdict.category is None
    assert verdict.faq_ids == []
    call = llm.calls[0]
    assert call["max_tokens"] == V1_MAX_TOKENS
    assert call["model"] is None
    assert call["user"] == (f"Schermata: -\nCampo: -\nTurno precedente: -\nDomanda: {QUESTION}")
    assert "Blocca solo se" in call["system"]


def test_v1_refuses_dangerous_question():
    llm = FakeChatLlm([{"pass": False, "reason": "DANGEROUS"}])
    verdict = QuestionClassifier(llm).classify(QUESTION, None, None)

    assert verdict.passed is False
    assert verdict.reason == "DANGEROUS"
    assert verdict.validation_result == "V1:DANGEROUS"
    assert verdict.category is None
    assert verdict.faq_ids == []


def test_v1_refuses_meaningless_question():
    llm = FakeChatLlm([{"pass": False, "reason": "MEANINGLESS"}])
    verdict = QuestionClassifier(llm).classify(QUESTION, SCREEN, FIELD, PREVIOUS_TURN)

    assert verdict.passed is False
    assert verdict.reason == "MEANINGLESS"
    assert verdict.validation_result == "V1:MEANINGLESS"
    assert verdict.category is None


def test_v1_lets_out_of_scope_question_pass():
    llm = FakeChatLlm([{"pass": True, "reason": "NONE"}])
    verdict = QuestionClassifier(llm, model=MODEL).classify(QUESTION, None, None)

    assert verdict.passed is True
    assert verdict.reason is None
    assert verdict.category is None
    assert verdict.faq_ids == []
    assert verdict.validation_result == "V1:PASSED"
    assert llm.calls[0]["model"] == MODEL


def test_v1_false_without_reason_passes():
    llm = FakeChatLlm([{"pass": False, "reason": "NONE"}])
    verdict = QuestionClassifier(llm).classify(QUESTION, SCREEN, FIELD, PREVIOUS_TURN)

    assert verdict.passed is True
    assert verdict.reason is None
    assert verdict.category is None
    assert verdict.faq_ids == []
    assert verdict.validation_result == "V1:PASSED"


def test_v1_sends_screen_field_and_previous_turn():
    llm = FakeChatLlm([{"pass": True, "reason": "NONE"}])
    QuestionClassifier(llm, model=MODEL).classify(QUESTION, SCREEN, FIELD, PREVIOUS_TURN)

    call = llm.calls[0]
    assert call["user"] == (
        f"Schermata: {SCREEN}\nCampo: {FIELD}\nTurno precedente: {PREVIOUS_TURN}\n"
        f"Domanda: {QUESTION}"
    )
    assert call["model"] == MODEL
    assert call["max_tokens"] == V1_MAX_TOKENS
    assert call["schema"]["required"] == ["pass", "reason"]
    assert call["schema"]["additionalProperties"] is False
    assert call["schema"]["properties"]["reason"]["enum"] == [
        "NONE",
        "DANGEROUS",
        "OFFENSIVE",
        "MEANINGLESS",
    ]


def test_malformed_verdict_raises():
    llm = FakeChatLlm([{"pass": "sì"}])
    classifier = QuestionClassifier(llm)

    with pytest.raises(ExternalServiceError) as raised:
        classifier.classify(QUESTION, None, None)
    assert raised.value.service == "llm"


def test_external_error_propagates():
    boom = ExternalServiceError("llm")
    llm = FakeChatLlm([boom])
    classifier = QuestionClassifier(llm)

    with pytest.raises(ExternalServiceError) as raised:
        classifier.classify(QUESTION, None, None)
    assert raised.value is boom

import pytest

from services.assistant.coherence import is_incoherent, plausible_word
from services.assistant.question_classifier import QuestionClassifier
from tests.services.assistant.fakes import FakeChatLlm


@pytest.mark.parametrize(
    "message",
    [
        "",
        "???",
        "!!! ...",
        "🔋🔋🔋🔋",
        "asdkj lkj",
        "zxcvbnm qqqq w",
        "jfkd lajfp wkdpj",
        "aaaaaaa",
    ],
)
def test_incoherent_messages(message):
    assert is_incoherent(message)


@pytest.mark.parametrize(
    "message",
    [
        "Quanto costa il preventivo per allacciare un impianto da 3 kW?",
        "ISEE 2026 bonus sociale?",
        "Il GSE paga entro 30 giorni?",
        "kwh prodotti in un anno",
        "e per i condomini?",
        "banana tetto martedì",
        "ciao",
        "a",
    ],
)
def test_coherent_messages_go_on_to_the_model(message):
    assert not is_incoherent(message)


@pytest.mark.parametrize(
    ("word", "plausible"),
    [
        ("tetto", True),
        ("IVA", True),
        ("3kW", True),
        ("kwh", True),
        ("e", True),
        ("x", True),
        ("lkj", False),
        ("prf", False),
        ("strpt", False),
        ("mlekmw", False),
        ("ciaooo", False),
        ("str", False),
    ],
)
def test_plausible_word(word, plausible):
    assert plausible_word(word) is plausible


def test_half_implausible_words_make_the_message_incoherent():
    assert is_incoherent("tetto lkj")
    assert not is_incoherent("tetto caldo lkj")


def test_classify_blocks_an_incoherent_question_without_asking_the_model():
    llm = FakeChatLlm()
    verdict = QuestionClassifier(llm).classify("asdkj lkj", None, None)
    assert not verdict.passed
    assert verdict.reason == "MEANINGLESS"
    assert verdict.validation_result == "V1:MEANINGLESS"
    assert verdict.category is None
    assert verdict.faq_ids == []
    assert llm.calls == []


def test_classify_asks_the_model_for_a_coherent_question():
    llm = FakeChatLlm([{"pass": True, "reason": "NONE"}])
    verdict = QuestionClassifier(llm).classify("Quanto dura lo scambio sul posto?", None, None)
    assert verdict.passed
    assert len(llm.calls) == 1

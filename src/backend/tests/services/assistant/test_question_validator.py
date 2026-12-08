"""What the deterministic checks of a question accept and refuse (TC_AI_1_1, TC_AI_1_2).

The validator is the only guard the question of the citizen meets before a model sees it
(`RNF_AF_6`), and it checks only what no model is needed to check: an empty question and one over
the length the `question` column stores are both `InvalidDataError` on the field `text`, the length
being measured once the outer spaces are gone. Everything else is handed over as it was written.
"""

import pytest

from errors import InvalidDataError
from models.question import MAX_QUESTION_LENGTH
from services.assistant.question_validator import QuestionValidator

QUESTION = "Quanto produce un impianto fotovoltaico sul tetto di casa mia?"
"""An ordinary question, which the validator hands over untouched."""

FULL_QUESTION = "d" * MAX_QUESTION_LENGTH
"""A question of exactly the longest length the validator accepts."""

TOO_LONG_QUESTION = "d" * (MAX_QUESTION_LENGTH + 1)
"""One character over that length, which no model is asked about."""

EMPTY = [None, "", "   ", "\t\n"]
"""Nothing the citizen typed, spaces and line breaks being nothing as well."""

EMPTY_MESSAGE = "La domanda è vuota"
"""What the citizen reads when there is no question to answer."""

TOO_LONG_MESSAGE = "La domanda supera i 1.000 caratteri"
"""What the citizen reads when the question is over the length the models are given."""


@pytest.mark.parametrize("text", EMPTY)
def test_tc_ai_1_1_empty_question(text):
    with pytest.raises(InvalidDataError) as raised:
        QuestionValidator().validate(text)

    assert raised.value.message == EMPTY_MESSAGE
    assert raised.value.fields == ["text"]
    assert raised.value.status == 400


def test_tc_ai_1_2_question_over_1000_characters():
    with pytest.raises(InvalidDataError) as raised:
        QuestionValidator().validate(TOO_LONG_QUESTION)

    assert raised.value.message == TOO_LONG_MESSAGE
    assert raised.value.fields == ["text"]
    assert raised.value.status == 400

    assert len(TOO_LONG_QUESTION) == MAX_QUESTION_LENGTH + 1
    assert len(FULL_QUESTION) == MAX_QUESTION_LENGTH
    assert QuestionValidator().validate(FULL_QUESTION) == FULL_QUESTION
    assert QuestionValidator().validate(f"  {FULL_QUESTION}  ") == FULL_QUESTION


def test_tc_ai_1_31_33_validate_strips_spaces():
    assert QuestionValidator().validate(f"  {QUESTION}  ") == QUESTION
    assert QuestionValidator().validate(f"\t{QUESTION}\n") == QUESTION
    assert QuestionValidator().validate(QUESTION) == QUESTION


def test_tc_ai_1_30_one_character_question():
    assert QuestionValidator().validate("a") == "a"

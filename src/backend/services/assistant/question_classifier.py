r"""The safety filter a question passes before anyone looks for its answer (SD_AI_1, UC_AI_1).

`classify` only decides whether the question has to be blocked: everything that is neither
dangerous, offensive nor meaningless goes through, the topic being none of its business. Whether
the knowledge base answers the question is up to the retrieval and to the model that writes the
answer, not to the classifier.

The model is asked for a JSON answer of its own shape and nothing but that answer is read: an
answer that does not fit the shape is a failure of the service, not an answer, and the retry on it
belongs to the connector. The prompt is the Italian file of `prompts`, read once when the
classifier is built.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from errors import ExternalServiceError
from external.llm_client_interface import LlmClientInterface
from models.question import QuestionCategory
from services.assistant.coherence import is_incoherent

PROMPTS_DIR = Path(__file__).parent / "prompts"
"""The folder the Italian prompt is read from, once when the classifier is built."""

V1_REASONS = ("DANGEROUS", "OFFENSIVE", "MEANINGLESS")
"""What the safety filter blocks a question with; anything else it lets through."""

NONE = "NONE"
"""The reason the model answers with when there is nothing to say."""

MEANINGLESS = "MEANINGLESS"
"""The reason of a question the coherence check finds incoherent, the model not being asked."""

V1_MAX_TOKENS = 64
"""The longest answer the safety filter may write."""

TYPES = {"boolean": bool, "string": str}
"""The Python type each JSON type of the schema stands for."""

V1_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["pass", "reason"],
    "properties": {
        "pass": {"type": "boolean"},
        "reason": {"type": "string", "enum": [NONE, *V1_REASONS]},
    },
}
"""The shape the safety filter answers in."""


@dataclass(frozen=True)
class Verdict:
    """What the safety filter decided about a question.

    Args:
        passed: Whether the question goes through.
        reason: The reason it does not, one of `V1_REASONS`; None when it passes.
        faq_ids: Always empty, the filter pointing to no FAQ.
        category: Always None, the category of a question being none of the filter's business.
        validation_result: What is stored on the question, `V1:PASSED`, `V1:OFFENSIVE` and so on.
    """

    passed: bool
    reason: str | None
    faq_ids: list[int]
    category: QuestionCategory | None
    validation_result: str


class QuestionClassifier:
    """The safety filter, answered by the model.

    The classifier is built once and is asked as many questions as needed, the prompt being read
    the once. Whatever the model answers is checked against the shape it was asked for before
    being read, the retry on an answer that does not fit being the connector's business.

    Args:
        llm: The connector the filter asks.
        model: The model to ask, `LLM_MODEL` when None; the service puts `VALIDATOR_MODEL`.
    """

    def __init__(self, llm: LlmClientInterface, *, model: str | None = None) -> None:
        self._llm = llm
        self._model = model
        self._prompts = {"v1": (PROMPTS_DIR / "validator_v1_it.txt").read_text(encoding="utf-8")}

    def classify(
        self,
        question: str,
        screen: str | None,
        field: str | None,
        previous_turn: str | None = None,
    ) -> Verdict:
        """Ask the safety filter whether the question has to be blocked (UC_AI_1, RNF_AF_6).

        A question the coherence check finds incoherent is blocked as `MEANINGLESS` without asking
        the model; any other question is asked as before.

        Args:
            question: The question of the citizen, the deterministic checks having let it through.
            screen: The screen the question was asked from, None when it was asked from nowhere.
            field: The field of that screen, None when there is none.
            previous_turn: What the citizen asked before, which gives sense to a follow-up.

        Returns:
            Verdict: The verdict of the filter, without a category and without FAQs.

        Raises:
            ExternalServiceError: The model answers with something other than what it was asked.
        """
        if is_incoherent(question):
            return Verdict(False, MEANINGLESS, [], None, f"V1:{MEANINGLESS}")
        user = "\n".join(
            [
                f"Schermata: {screen or '-'}",
                f"Campo: {field or '-'}",
                f"Turno precedente: {previous_turn or '-'}",
                f"Domanda: {question}",
            ]
        )
        answer = self._ask(self._prompts["v1"], user)
        if answer["pass"] or answer["reason"] == NONE:
            return Verdict(True, None, [], None, "V1:PASSED")
        return Verdict(False, answer["reason"], [], None, f"V1:{answer['reason']}")

    def _ask(self, system: str, user: str) -> dict:
        """Ask the model, and check the answer against the shape it was asked for.

        Args:
            system: The system message, in Italian.
            user: The user message.

        Returns:
            dict: The answer, once every key the schema asks has been found with the right type
                and one of the values it allows.

        Raises:
            ExternalServiceError: The answer does not fit the shape; the retry on a malformed
                answer is the connector's, so what comes back here is the failure itself.
        """
        answer = self._llm.complete_json(
            system, user, schema=V1_SCHEMA, max_tokens=V1_MAX_TOKENS, model=self._model
        )
        for key in V1_SCHEMA["required"]:
            spec = V1_SCHEMA["properties"][key]
            value = answer.get(key)
            if not isinstance(value, TYPES[spec["type"]]) or (
                "enum" in spec and value not in spec["enum"]
            ):
                raise ExternalServiceError("llm")
        return answer

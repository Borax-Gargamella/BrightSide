"""The deterministic checks a question passes before any model sees it (SD_AI_1, RNF_AF_6).

The validator is what stands between what the citizen types and the rest of the assistant, and it
only checks what no model is needed to check: the question being neither empty nor longer than the
length the `question` column stores. What is offensive or without meaning is not its business, the
classifier judging that, and the answer to the citizen is always one of the fixed texts of
`services.assistant.messages`, never a text written for the occasion.
"""

from __future__ import annotations

from errors import InvalidDataError
from models.question import MAX_QUESTION_LENGTH


class QuestionValidator:
    """Deterministic checks of a question, before any model sees it (SD_AI_1)."""

    def validate(self, text: str | None) -> str:
        """Return the question without its outer spaces, ready for the classifier.

        Args:
            text: The question as the citizen sent it, which may be None or hold spaces only.

        Returns:
            str: The question with its outer spaces removed, no longer than `MAX_QUESTION_LENGTH`.

        Raises:
            InvalidDataError: The question is empty, or it is longer than `MAX_QUESTION_LENGTH`
                once its outer spaces are removed. The field at fault is `text`.
        """
        stripped = (text or "").strip()
        if not stripped:
            raise InvalidDataError("La domanda è vuota", fields=["text"])
        if len(stripped) > MAX_QUESTION_LENGTH:
            raise InvalidDataError("La domanda supera i 1.000 caratteri", fields=["text"])
        return stripped

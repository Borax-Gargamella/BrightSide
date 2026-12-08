"""Fakes of the parts of the assistant the conversation service is built from.

- `FakeClassifier` gives the prepared V1 verdicts in order and records the calls.
- `FakeRetriever` gives the prepared evidence and records the calls.
- `FakeGenerator` gives the prepared answers, from the material and without it, in order, records
  the calls, and cites with the real `AnswerGenerator.cite`.
- `make_service` builds an `AssistantSupportService` on the real `AssistantDAO` of the SQLite of
  the tests, with these fakes and a `FakeClock`.
- `passed_v1`, `refused_v1`, `answer`, `no_material` build the values the fakes give.
"""

from dataclasses import dataclass, field

from dao.assistant_dao import AssistantDAO
from services.assistant.answer_generator import AnswerGenerator, GeneratedAnswer, NoMaterialAnswer
from services.assistant.assistant_support_service import AssistantSettings, AssistantSupportService
from services.assistant.content_retriever import Evidence, RetrievalResult
from services.assistant.question_classifier import Verdict
from services.assistant.question_validator import QuestionValidator
from services.assistant.retrieval_log import RetrievalLog
from tests.services.assistant.fakes import FakeChatLlm, FakeClock, make_evidence

SECRET = "test-secret"


def passed_v1() -> Verdict:
    return Verdict(True, None, [], None, "V1:PASSED")


def refused_v1(reason: str) -> Verdict:
    return Verdict(False, reason, [], None, f"V1:{reason}")


def answer(
    text: str = "Una CER condivide energia [1].",
    section: str | None = None,
    show_faqs: bool = False,
) -> GeneratedAnswer:
    return GeneratedAnswer(text, [], section, show_faqs)


def no_material(
    text: str = "Non ho trovato una risposta nei contenuti ufficiali.",
    in_topic: bool = True,
) -> NoMaterialAnswer:
    return NoMaterialAnswer(text, in_topic)


@dataclass
class FakeClassifier:
    """V1 answered from a list, one verdict per call; `passed` when the list runs out."""

    v1: list = field(default_factory=list)
    clock: FakeClock | None = None
    seconds: float = 0.0
    classify_calls: list = field(default_factory=list)

    def classify(self, question, screen, field_, previous_turn=None):
        self.classify_calls.append((question, screen, field_, previous_turn))
        self._spend()
        return self._next(self.v1, passed_v1)

    def _spend(self):
        if self.clock is not None:
            self.clock.advance(self.seconds)

    @staticmethod
    def _next(items, default):
        if not items:
            return default()
        item = items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@dataclass
class FakeRetriever:
    """The same evidence for every question (none when `evidence` is empty)."""

    evidence: list[Evidence] = field(default_factory=lambda: make_evidence(3))
    calls: list = field(default_factory=list)
    changed: set = field(default_factory=set)

    def is_faithful(self, file, text):
        return text not in self.changed

    def retrieve(self, question, screen, field_, previous_turn=None):
        self.calls.append((question, screen, field_, previous_turn))
        return RetrievalResult(
            list(self.evidence), False, RetrievalLog.start("structured", question)
        )


@dataclass
class FakeGenerator:
    """Answers from lists, one per call, with a default when a list runs out; `cite` is real."""

    answers: list = field(default_factory=list)
    fallbacks: list = field(default_factory=list)
    clock: FakeClock | None = None
    seconds_per_answer: float = 0.0
    generate_calls: list = field(default_factory=list)
    fallback_calls: list = field(default_factory=list)

    def generate(self, question, contents):
        self.generate_calls.append((question, list(contents)))
        if self.clock is not None:
            self.clock.advance(self.seconds_per_answer)
        return FakeClassifier._next(self.answers, answer)

    def answer_without_material(self, question):
        self.fallback_calls.append(question)
        if self.clock is not None:
            self.clock.advance(self.seconds_per_answer)
        return FakeClassifier._next(self.fallbacks, no_material)

    def cite(self, generated, contents):
        return AnswerGenerator(FakeChatLlm()).cite(generated, contents)


@dataclass
class Assistant:
    """A service with its fakes, so that a test can prepare them and look at their calls."""

    service: AssistantSupportService
    dao: AssistantDAO
    classifier: FakeClassifier
    retriever: FakeRetriever
    generator: FakeGenerator
    clock: FakeClock


def make_service(database, *, clock: FakeClock | None = None, **settings) -> Assistant:
    """An `AssistantSupportService` on the real DAO of the test database, with fakes.

    Args:
        database: The `database` fixture of `tests/conftest.py`.
        clock: The clock of the service; a new `FakeClock` when None.
        **settings: Overrides of `AssistantSettings` (secret `SECRET`, timeout 10 s by default).

    Returns:
        The service and its fakes.
    """
    clock = clock or FakeClock()
    dao = AssistantDAO(database.session)
    classifier = FakeClassifier(clock=clock)
    retriever = FakeRetriever()
    generator = FakeGenerator(clock=clock)
    service = AssistantSupportService(
        dao,
        QuestionValidator(),
        classifier,
        retriever,
        generator,
        AssistantSettings(secret_key=SECRET, **settings),
        now=clock.now,
        timer=clock.timer,
    )
    return Assistant(service, dao, classifier, retriever, generator, clock)

"""The state machine of the assistant: one question, from the checks to the answer (SD_AI_1).

Everything the citizen asks goes through here, and nothing of what the models say reaches the
citizen as it is: the deterministic checks come first, then the block and the hourly limit of the
conversation, then the safety filter, the retrieval and the answer. Whenever the retrieval finds
some material the model has to answer from it, asking for the link to the FAQs when the material
is not enough; when it finds nothing, the model writes a short generic answer from the question
alone and the link to the FAQs is always shown. The FAQs themselves never reach the model. The
refusals of the safety filter are the fixed texts of `messages`, and what the database keeps is the
outcome of every question, answer or no answer.

The conversation of a user is found by `owner_key`, the user id never being stored, and the flow
is the only thing that writes the conversation besides the questions and their answers. The
validator, the classifier, the retrieval and the generator are given to the service, which asks
them what they were built for and never decides in their place.
"""

import datetime
import json
import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from dao.assistant_dao_interface import AssistantDAOInterface
from errors import ConversationBlockedError, ExternalServiceError, RateLimitError
from models.answer import Answer
from models.conversation import Conversation
from models.question import Question, QuestionCategory
from services.assistant import messages
from services.assistant.answer_generator import (
    SOURCE_LINK,
    AnswerGenerator,
    CitedAnswer,
    CitedSource,
    GeneratedAnswer,
    NoMaterialAnswer,
)
from services.assistant.content_retriever import ContentRetriever
from services.assistant.owner_key import owner_key
from services.assistant.question_classifier import QuestionClassifier, Verdict
from services.assistant.question_validator import QuestionValidator

MAX_WARNINGS = 3
"""The warnings after which the conversation of a user is suspended."""

ANSWER, NOT_ANSWERED, REFUSED = "ANSWER", "NOT_ANSWERED", "REFUSED"
"""The three outcomes the assistant gives the citizen."""

ANSWERED = "ANSWERED"
"""What is stored on a question that got its answer."""

ERROR = "ERROR"
"""What is logged, and stored on the question, when a model failed or ran out of time."""

REFUSED_RESULTS = ("V1:", "V3:INJECTION", "V3:UNSAFE")
"""The stored results the history shows as a refusal; every other one is without an answer.

The `V3:` ones are no longer written, the answer not being checked by a model any more, but
questions stored before still carry them.
"""

MEANINGLESS = "MEANINGLESS"
"""The reason of the safety filter that asks the citizen to try again in another way."""

NOT_IN_KB = "NOT_IN_KB"
"""The reason of a question about energy the retrieval found nothing for."""

OUT_OF_SCOPE = "OUT_OF_SCOPE"
"""The reason of a question the retrieval found nothing for that is not about energy at all."""

FAQ_LINK = "/api/assistant/faqs"
"""The link to the FAQs the reply carries, the interface opening it under the answer."""

HOME_SCREEN = "Home"
"""The screen the conversation is written under when it is created by a question."""

ONE_HOUR = datetime.timedelta(hours=1)
"""How long the hourly limit of a conversation counts for."""

LOGGER = logging.getLogger(__name__)
"""The logger the one line of every question goes to."""


def _utc_now() -> datetime.datetime:
    """The moment it is now, in UTC, the clock the service uses when it is not given one.

    Returns:
        datetime: The current time, with a timezone.
    """
    return datetime.datetime.now(datetime.UTC)


def _aware(moment: datetime.datetime) -> datetime.datetime:
    """The moment of the database as an aware one, SQLite giving back naive datetimes.

    Args:
        moment: What the database gives back for a column with a timezone.

    Returns:
        datetime: The same moment, in UTC when it came without a timezone.
    """
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=datetime.UTC)


def _outcome_of(validation_result: str | None) -> str:
    """The outcome the history shows for a result stored on a question.

    Args:
        validation_result: What was stored on the question, `ANSWERED`, `V1:OFFENSIVE` and so on.

    Returns:
        str: `ANSWER` for an answered question, `REFUSED` for the refusals, the rest being
            questions that never got an answer.
    """
    if validation_result == ANSWERED:
        return ANSWER
    if validation_result is not None and validation_result.startswith(REFUSED_RESULTS):
        return REFUSED
    return NOT_ANSWERED


def _stored_citations(answer: Answer | None) -> list[dict]:
    """The sources of a stored answer, as the app shows them.

    Args:
        answer: The answer of the exchange, None when the question has none.

    Returns:
        list: One entry per source with `n`, `document`, `path`, `summary` (None when the answer
            was stored without it) and `link`, where the source is read in full; empty when
            nothing is listed.
    """
    if answer is None or not answer.cited_sources:
        return []
    return [
        {
            "n": source["n"],
            "document": source["document"],
            "path": source["path"],
            "summary": source.get("summary"),
            "link": SOURCE_LINK.format(id=source["chunk_id"]),
        }
        for source in json.loads(answer.cited_sources)
    ]


@dataclass(frozen=True)
class AssistantSettings:
    """What the flow needs from the configuration of the deployment.

    Args:
        secret_key: The secret the key of the conversation is the HMAC of.
        block_minutes: How long the conversation is suspended after the last warning.
        max_exchanges: How many exchanges the conversation of a user keeps.
        rate_limit_per_hour: How many questions one user may ask within an hour.
        timeout_seconds: How long one question may take before the models are given up on.
    """

    secret_key: str
    block_minutes: int = 10
    max_exchanges: int = 50
    rate_limit_per_hour: int = 30
    timeout_seconds: float = 10.0


@dataclass(frozen=True)
class Exchange:
    """One exchange of the history, as the app shows it when the conversation opens.

    Args:
        question: What the citizen asked.
        asked_at: The moment the question was asked.
        outcome: `ANSWER`, `NOT_ANSWERED` or `REFUSED`, from what was stored with the question.
        answer: The answer the citizen was given, None when there was none.
        citations: One entry per source, with `n`, `document`, `path`, `summary` and `link`.
    """

    question: str
    asked_at: datetime.datetime
    outcome: str
    answer: str | None
    citations: list[dict]


@dataclass(frozen=True)
class ConversationView:
    """What opening the conversation of a user gives the app.

    Args:
        ai_notice: The notice that stands above every answer the assistant generates.
        history: The exchanges the conversation kept, oldest first.
        warnings_left: How many warnings are left before the conversation is suspended.
        blocked_until: When the conversation opens again, None when it is not suspended.
    """

    ai_notice: str
    history: list[Exchange]
    warnings_left: int
    blocked_until: datetime.datetime | None


@dataclass(frozen=True)
class AssistantReply:
    """What the answer to one question is made of, as the API hands it to the app.

    Args:
        outcome: `ANSWER`, `NOT_ANSWERED` or `REFUSED`.
        reason: The reason of the outcome, None when the citizen got an answer.
        message: The Italian text the citizen reads when there is no answer: the fixed one of a
            refusal, the generic one the model wrote when the retrieval found nothing.
        answer: What the model answered from the material, None when the citizen got no answer.
        citations: The sources the answer cites, as the answer gives them.
        suggested_section: The section of the app the citizen is sent to, None when nobody.
        faq_link: The link to the FAQs the interface shows under the answer, None when none.
        contacts: The offices the citizen may write to, `office`, `email` and `phone`.
        topics: The topics the assistant answers on, only for `OUT_OF_SCOPE`.
        warnings_left: How many warnings are left before the conversation is suspended.
        blocked_until: When the conversation opens again, None when it is not suspended.
    """

    outcome: str
    reason: str | None
    message: str | None
    answer: str | None
    citations: list[CitedSource]
    suggested_section: str | None
    faq_link: str | None
    contacts: list[dict]
    topics: list[str]
    warnings_left: int
    blocked_until: datetime.datetime | None


@dataclass(frozen=True)
class _Outcome:
    """What one question ended with, before the database and the reply are written.

    Args:
        outcome: `ANSWER`, `NOT_ANSWERED`, `REFUSED` or `ERROR`.
        validation_result: What is stored on the question, `ANSWERED`, `V1:OFFENSIVE` and so on.
        reason: The reason of the outcome, None when there is none to show.
        message: The text the citizen reads when there is no answer, None when there is one.
        category: The category stored on the question, None when no control gave one.
        warning: Whether this outcome counts as a warning of the conversation.
        answer: The answer of the model, None when the citizen gets no answer.
        citations: The sources the answer cites.
        suggested_section: The section of the app the answer points the citizen to.
        faq_link: Whether the link to the FAQs is shown with this outcome.
        contacts: Whether the offices are shown with this outcome.
        topics: Whether the topics of the assistant are shown with this outcome.
    """

    outcome: str
    validation_result: str
    reason: str | None = None
    message: str | None = None
    category: QuestionCategory | None = None
    warning: bool = False
    answer: str | None = None
    citations: list[CitedSource] = field(default_factory=list)
    suggested_section: str | None = None
    faq_link: bool = False
    contacts: bool = False
    topics: bool = False


class _Clock:
    """The clock of one question: when its time ran out, and how long each step took.

    Args:
        timer: The monotonic clock the steps are measured on.
        seconds: How long the whole question may take.
    """

    def __init__(self, timer: Callable[[], float], seconds: float) -> None:
        self._timer = timer
        self._deadline = timer() + seconds
        self.steps: dict[str, int] = {}

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        """Time one step of the flow, giving up on the question when the time ran out.

        Args:
            name: The name the step is written under in the log of the question.

        Yields:
            None: The step, its time being written down as soon as it is over.

        Raises:
            ExternalServiceError: The time given to the whole question ended during this step.
        """
        started = self._timer()
        yield
        self.steps[name] = round((self._timer() - started) * 1000)
        if self._timer() > self._deadline:
            raise ExternalServiceError("llm")


class AssistantSupportService:
    """The flow of one question, with the warnings and the limits of the conversation (UC_AI_1).

    Args:
        dao: The data access of the assistant, the conversation and its exchanges living there.
        validator: The deterministic checks the question passes before any model sees it.
        classifier: The safety filter, answered by the model.
        retriever: The pipeline that finds the evidence an answer is built on.
        generator: The model that writes the answer, from the evidence or a generic one.
        settings: The limits of the flow and the secret the conversations are found by.
        now: Where the service takes the current time from.
        timer: The monotonic clock the timeout of one question is measured on.
        logger: The logger the one line of every question goes to.
    """

    def __init__(
        self,
        dao: AssistantDAOInterface,
        validator: QuestionValidator,
        classifier: QuestionClassifier,
        retriever: ContentRetriever,
        generator: AnswerGenerator,
        settings: AssistantSettings,
        *,
        now: Callable[[], datetime.datetime] = _utc_now,
        timer: Callable[[], float] = time.perf_counter,
        logger: logging.Logger = LOGGER,
    ) -> None:
        self._dao = dao
        self._validator = validator
        self._classifier = classifier
        self._retriever = retriever
        self._generator = generator
        self._settings = settings
        self._now = now
        self._timer = timer
        self._logger = logger

    def start_conversation(
        self, user_id: int | str, screen: str, field: str | None
    ) -> ConversationView:
        """The conversation of the user, created when it is missing, with the history it has.

        Args:
            user_id: Who the citizen is; only the key of it is ever stored.
            screen: The screen the assistant was opened from.
            field: The field the help icon was clicked on, None when it was a screen.

        Returns:
            ConversationView: The notice, the exchanges kept, the warnings left and the moment
                the conversation opens again when it is suspended.
        """
        conversation = self._conversation(user_id, screen, field)
        return ConversationView(
            ai_notice=messages.AI_NOTICE,
            history=self._history(conversation),
            warnings_left=MAX_WARNINGS - conversation.warnings,
            blocked_until=conversation.blocked_until,
        )

    def close_conversation(self, user_id: int | str) -> None:
        """Close the conversation of the user: nothing is stored, the view closes on the app.

        Args:
            user_id: Who the citizen is, the conversation being found by the key of it; nothing of
                the user is written down, the closing being something the app does on its own.
        """

    def clear_conversation(self, user_id: int | str) -> None:
        """Delete every exchange of the conversation of the user, the counters staying as they are.

        Args:
            user_id: Who the citizen is; only the key of it is ever stored.
        """
        conversation = self._dao.find_conversation(owner_key(user_id, self._settings.secret_key))
        if conversation is not None:
            self._dao.clear_exchanges(conversation)

    def handle_question(self, user_id: int | str, text: str | None) -> AssistantReply:
        """One question of the citizen, from the deterministic checks to the answer.

        The question is checked first, nothing being written when it does not pass; the
        conversation, the block and the hourly limit come after it. What the models and the
        retrieval answer is then walked in order, a warning being written whenever one is due and
        every question being stored with the result it got.

        Args:
            user_id: Who the citizen is; only the key of it is ever stored.
            text: The question as it was sent.

        Returns:
            AssistantReply: What the citizen gets: the answer with its sources, or the fixed text
                of the outcome with the link to the FAQs and the contacts it asks for, the
                warnings left and the block of the conversation.

        Raises:
            InvalidDataError: The question is empty or longer than what may be asked.
            ConversationBlockedError: The conversation is still suspended.
            RateLimitError: The questions of this hour for this user being over.
            ExternalServiceError: A model failed or the time of the question ran out; the
                question is stored with the error, and the error is given back as it is.
        """
        text = self._validator.validate(text)
        key = owner_key(user_id, self._settings.secret_key)
        # A question keeps the screen and the field of the last opening; Home when never opened.
        conversation = self._dao.find_conversation(key) or self._dao.get_or_create_conversation(
            key, HOME_SCREEN, None, self._now()
        )
        self._check_block(conversation)
        self._count_question(conversation)
        clock = _Clock(self._timer, self._settings.timeout_seconds)
        try:
            outcome = self._flow(conversation, text, clock)
        except ExternalServiceError as error:
            self._record(conversation, text, f"ERROR:{error.service}")
            self._log(ERROR, error.service, clock.steps)
            raise
        if outcome.warning:
            self._warn(conversation)
        self._record(
            conversation,
            text,
            outcome.validation_result,
            outcome.category,
            outcome.answer,
            outcome.citations,
            outcome.suggested_section,
        )
        self._log(outcome.outcome, outcome.reason, clock.steps)
        return self._reply(conversation, outcome)

    def _conversation(self, user_id: int | str, screen: str, field: str | None) -> Conversation:
        """The conversation of the user, the screen and the field of this opening being written.

        Args:
            user_id: Who the citizen is; only the key of it is ever stored.
            screen: The screen the assistant was opened from.
            field: The field the help icon was clicked on, None when it was a screen.

        Returns:
            Conversation: The conversation of that key, the one found or the one just created.
        """
        key = owner_key(user_id, self._settings.secret_key)
        return self._dao.get_or_create_conversation(key, screen, field, self._now())

    def _check_block(self, conversation: Conversation) -> None:
        """Give up on the question while the conversation is suspended, open it when its time is up.

        Args:
            conversation: The conversation of the user.

        Raises:
            ConversationBlockedError: The block is still on; when it is over, it is taken off and
                the conversation goes on.
        """
        if conversation.blocked_until is None:
            return
        if _aware(conversation.blocked_until) > self._now():
            raise ConversationBlockedError(conversation.blocked_until)
        conversation.blocked_until = None
        self._dao.save_conversation_state(conversation)

    def _count_question(self, conversation: Conversation) -> None:
        """Count this question into the hour of the conversation, a new hour starting when needed.

        Args:
            conversation: The conversation of the user.

        Raises:
            RateLimitError: The questions of this hour being over the limit.
        """
        now = self._now()
        if (
            conversation.rate_window_start is None
            or now - _aware(conversation.rate_window_start) >= ONE_HOUR
        ):
            conversation.rate_window_start = now
            conversation.rate_count = 0
        if conversation.rate_count >= self._settings.rate_limit_per_hour:
            raise RateLimitError()
        conversation.rate_count += 1
        self._dao.save_conversation_state(conversation)

    def _flow(self, conversation: Conversation, text: str, clock: _Clock) -> _Outcome:
        """Walk the flow of one question, every step being timed on the clock of the question.

        The safety filter comes first, then the retrieval. When the retrieval finds some material
        the model has to answer from it, and the citizen gets that answer with its sources and the
        link to the FAQs when the model asked for it; when it finds nothing, or the model still
        writes nothing, the model is asked the short generic answer from the question alone.

        Args:
            conversation: The conversation of the user, the block and the limit having been checked.
            text: The question, the deterministic checks having let it through.
            clock: The clock of this question, which gives up on it when its time is over.

        Returns:
            _Outcome: What the question ended with, the question not being written yet.

        Raises:
            ExternalServiceError: One of the models failed, or the time of the question ran out.
        """
        previous = self._previous_turn(conversation)
        with clock.step("v1"):
            verdict = self._classifier.classify(
                text, conversation.screen, conversation.source_field, previous
            )
        if not verdict.passed:
            return self._refused_question(verdict)

        with clock.step("retrieval"):
            result = self._retriever.retrieve(
                text, conversation.screen, conversation.source_field, previous
            )
        if result.evidence:
            with clock.step("answer"):
                generated = self._generator.generate(text, result.evidence)
            if generated.text:
                return self._answered(self._generator.cite(generated, result.evidence), generated)
            prefix = "ANSWER:EMPTY"
        else:
            prefix = "RETRIEVAL"

        with clock.step("no_material"):
            fallback = self._generator.answer_without_material(text)
        return self._no_answer(fallback, prefix)

    def _previous_turn(self, conversation: Conversation) -> str | None:
        """What the citizen asked before, which gives sense to a follow-up.

        Args:
            conversation: The conversation of the user.

        Returns:
            str: The last question with its answer, the question alone when it had none, None when
                the conversation has no exchanges yet.
        """
        exchanges = self._dao.list_exchanges(conversation)
        if not exchanges:
            return None
        last = exchanges[-1]
        if last.answer is None:
            return last.text
        return f"{last.text}\n{last.answer.text}"

    def _refused_question(self, verdict: Verdict) -> _Outcome:
        """The answer to a question the safety filter did not let through, a warning it being one.

        Args:
            verdict: The verdict of the safety filter, with the reason it blocked the question for.

        Returns:
            _Outcome: The refusal, with the text that asks the citizen to try again when the
                question had no meaning, and the one for everything else.
        """
        message = (
            messages.REFUSED_MEANINGLESS
            if verdict.reason == MEANINGLESS
            else messages.REFUSED_UNSAFE_QUESTION
        )
        return _Outcome(
            REFUSED, verdict.validation_result, reason=verdict.reason, message=message, warning=True
        )

    def _no_answer(self, fallback: NoMaterialAnswer, prefix: str) -> _Outcome:
        """The answer to a question the knowledge base gave no material for.

        Args:
            fallback: The generic answer the model wrote from the question alone.
            prefix: Where the flow stopped, `RETRIEVAL` when nothing was found and `ANSWER:EMPTY`
                when the model wrote nothing from the material it was given.

        Returns:
            _Outcome: The text of the model, always with the link to the FAQs; the offices and
                the topics too when the question is not about energy. No warning, none of this
                being the fault of the citizen.
        """
        reason = NOT_IN_KB if fallback.in_topic else OUT_OF_SCOPE
        return _Outcome(
            NOT_ANSWERED,
            f"{prefix}:{reason}",
            reason=reason,
            message=fallback.text,
            category=QuestionCategory.IN_SCOPE
            if fallback.in_topic
            else QuestionCategory.OUT_OF_SCOPE,
            faq_link=True,
            contacts=not fallback.in_topic,
            topics=not fallback.in_topic,
        )

    def _answered(self, cited: CitedAnswer, generated: GeneratedAnswer) -> _Outcome:
        """The answer the model wrote from the material, with the sources it cites.

        Args:
            cited: The answer with every piece of evidence shown listed under it.
            generated: The answer as the model wrote it, with the section and the link it asked for.

        Returns:
            _Outcome: The answer, its sources, the section the model suggested and the link to
                the FAQs when the model asked for it, the material not being enough.
        """
        return _Outcome(
            ANSWER,
            ANSWERED,
            category=QuestionCategory.IN_SCOPE,
            answer=cited.text,
            citations=list(cited.sources),
            suggested_section=generated.suggested_section,
            faq_link=generated.show_faqs,
        )

    def _warn(self, conversation: Conversation) -> None:
        """One more warning on the conversation, the third one suspending it.

        Args:
            conversation: The conversation of the user, the counter being written back.
        """
        conversation.warnings += 1
        if conversation.warnings >= MAX_WARNINGS:
            conversation.blocked_until = self._now() + datetime.timedelta(
                minutes=self._settings.block_minutes
            )
            conversation.warnings = 0
        self._dao.save_conversation_state(conversation)

    def _record(
        self,
        conversation: Conversation,
        text: str,
        validation_result: str,
        category: QuestionCategory | None = None,
        answer: str | None = None,
        citations: list[CitedSource] | None = None,
        suggested_section: str | None = None,
    ) -> None:
        """Write the question with what it got, the answer with its sources when it has one.

        Args:
            conversation: The conversation the question belongs to.
            text: The question as the deterministic checks left it.
            validation_result: What the flow decided for this question.
            category: The category of the question, when a control gave one.
            answer: The text of the answer shown to the citizen, None when there is none.
            citations: The sources the answer cites, the ones written with it.
            suggested_section: The section of the app the answer points to.
        """
        answer_row = None
        if answer is not None:
            answer_row = Answer(
                text=answer,
                cited_sources=json.dumps(
                    [
                        {
                            "n": source.n,
                            "chunk_id": source.chunk_id,
                            "doc_id": str(source.doc_id),
                            "document": source.document,
                            "path": list(source.path),
                            "summary": source.summary,
                        }
                        for source in (citations or [])
                    ],
                    ensure_ascii=False,
                ),
                suggested_section=suggested_section,
            )
        self._dao.add_to_conversation(
            conversation,
            Question(
                text=text,
                validation_result=validation_result,
                category=category,
                asked_at=self._now(),
            ),
            answer_row,
            [source.chunk_id for source in citations or []],
            self._settings.max_exchanges,
        )

    def _reply(self, conversation: Conversation, outcome: _Outcome) -> AssistantReply:
        """What the flow hands to the app, the counters of the conversation being the last ones.

        Args:
            conversation: The conversation of the user, the question already written.
            outcome: What the question ended with.

        Returns:
            AssistantReply: The reply, with the FAQ link and the contacts the outcome asks for.
        """
        return AssistantReply(
            outcome=outcome.outcome,
            reason=outcome.reason,
            message=outcome.message,
            answer=outcome.answer,
            citations=list(outcome.citations),
            suggested_section=outcome.suggested_section,
            faq_link=FAQ_LINK if outcome.faq_link else None,
            contacts=self._contacts() if outcome.contacts else [],
            topics=list(messages.TOPICS) if outcome.topics else [],
            warnings_left=MAX_WARNINGS - conversation.warnings,
            blocked_until=conversation.blocked_until,
        )

    def _history(self, conversation: Conversation) -> list[Exchange]:
        """The exchanges of the conversation, oldest first, as the app shows them.

        Args:
            conversation: The conversation to show.

        Returns:
            list: One entry per exchange, with the outcome the result stored on the question gives.
        """
        return [
            Exchange(
                question=question.text,
                asked_at=question.asked_at,
                outcome=_outcome_of(question.validation_result),
                answer=question.answer.text if question.answer is not None else None,
                citations=_stored_citations(question.answer),
            )
            for question in self._dao.list_exchanges(conversation)
        ]

    def _contacts(self) -> list[dict]:
        """The offices the citizen may write to, as the app shows them.

        Returns:
            list: One entry per office, with `office`, `email` and `phone`.
        """
        return [
            {"office": contact.office, "email": contact.email, "phone": contact.phone}
            for contact in self._dao.get_office_contacts()
        ]

    def _log(self, outcome: str, reason: str | None, steps: dict[str, int]) -> None:
        """The one line every question leaves behind: the outcome, the reason and the times.

        Neither the question nor the answer ever appear in it, the answer of a citizen being
        something the service does not write down.

        Args:
            outcome: What the question ended with.
            reason: The reason of that outcome, None when there is none.
            steps: How many milliseconds each step of the flow took.
        """
        self._logger.info(
            "assistant answer: outcome %s, reason %s, milliseconds %s",
            outcome,
            reason if reason is not None else "-",
            steps,
        )

    def list_faqs(self) -> list[dict]:
        """The static FAQs the assistant shows, exactly as the database keeps them.

        The endpoint of the FAQs asks nothing to the models: it is the page `FAQ_LINK` points to,
        the one the interface opens under an answer.

        Returns:
            list: One entry per FAQ, with `id`, `question` and `answer`, by id.
        """
        return [
            {"id": faq.id, "question": faq.question, "answer": faq.answer}
            for faq in self._dao.list_static_faqs()
        ]

    def get_source(self, content_id: int) -> dict | None:
        """One source listed under an answer, as the citizen reads it in full.

        The endpoint of a source asks nothing to the models: it is the page the `link` of every
        source points to.

        Args:
            content_id: The id of the content of the index the source was cut from.

        Returns:
            dict | None: `id`, `document`, `document_summary`, `path`, `text` and `summary`; None
                when the index has no such content, or when its text is not the one of its
                document of the knowledge base, which is never shown changed.
        """
        row = self._dao.get_source(content_id)
        if row is None:
            return None
        if not self._retriever.is_faithful(row.file, row.text):
            self._logger.warning(
                "source %s not shown: its text differs from its document", content_id
            )
            return None
        return {
            "id": row.content_id,
            "document": row.document_title,
            "document_summary": row.document_summary,
            "path": list(row.heading_path),
            "text": row.text,
            "summary": row.summary,
        }

    def list_contacts(self) -> list[dict]:
        """The offices the citizen may write to, exactly as the database keeps them.

        Returns:
            list: One entry per office, with `office`, `email` and `phone`, by id.
        """
        return self._contacts()

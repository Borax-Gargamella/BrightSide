"""A first pass of the conversation service on the fakes of `service_fakes`."""

from models.answer import Answer
from models.question import Question
from tests.services.assistant.service_fakes import make_service


def test_answer_is_stored_with_its_sources(database):
    assistant = make_service(database)

    reply = assistant.service.handle_question(7, "Che cos'è una CER?")

    assert reply.outcome == "ANSWER"
    assert reply.answer == "Una CER condivide energia [1]."
    assert [source.chunk_id for source in reply.citations] == [101, 102, 103]
    question = database.session.query(Question).one()
    assert question.validation_result == "ANSWERED"
    assert database.session.query(Answer).one().cited_sources


def test_default_clock_is_utc():
    from services.assistant.assistant_support_service import _utc_now

    assert _utc_now().utcoffset().total_seconds() == 0

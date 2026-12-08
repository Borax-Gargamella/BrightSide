"""What the generator shows the model and what it gets back, the sources listed under the answer.

The model is the fake of the tests, so every test reads the message and the shape the generator
sent and answers with the JSON the model would have written: the material is the question and the
evidence it was given and nothing else, the note of a document rides along with its evidence, and
an answer that does not fit the shape is a failure of the service (UC_AI_1, TC_AI_1_7). The FAQs
never go into the prompts, the model only switching on the link to them; without material the model
sees the question alone. The model writes no citation: `cite` lists every piece of evidence it was
shown under the answer, with its summary and the link where it is read in full.
"""

import dataclasses
import uuid
from pathlib import Path

import pytest
import yaml

from errors import ExternalServiceError
from services.assistant.answer_generator import (
    ANSWER_MAX_TOKENS,
    ANSWER_SCHEMA,
    NO_MATERIAL_MAX_TOKENS,
    NO_MATERIAL_SCHEMA,
    AnswerGenerator,
    GeneratedAnswer,
    load_source_notes,
)
from services.assistant.messages import SUGGESTED_SECTIONS
from tests.services.assistant.fakes import FakeChatLlm, make_evidence

QUESTION = "Come funziona lo scambio sul posto per un condominio?"
"""The question of the citizen, the same one every test asks."""

MODEL = "answer-model"
"""The model the generator is built with when the test wants one of its own."""

SEPARATOR = " › "
"""What separates the title of a document from its headings in the material of the model."""

TITLE = "Guida alle comunità energetiche"
"""The document title the fake evidence carries."""

REPLY = {
    "answer": "Lo scambio sul posto.",
    "show_faqs": False,
    "suggested_section": "Profilo",
}
"""The answer the model gives back, the one the tests copy and change."""

NO_MATERIAL = {"topic": "IN_TOPIC", "answer": "Non ho trovato una risposta."}
"""The answer of the model when the retrieval found nothing, the one the tests copy and change."""

NOTE = "Nota X"
"""The note of the second document, the one the generator is built with."""


def material(count: int, notes: dict[int, str] | None = None) -> str:
    """The material the generator is expected to send: the first `count` pieces of evidence."""
    blocks = []
    for number in range(1, count + 1):
        block = f"[S{number}] Documento: {TITLE}{SEPARATOR}Capitolo 1{SEPARATOR}Sezione {number}"
        if notes and number in notes:
            block = f"{block}\nNota sul documento: {notes[number]}"
        blocks.append(f"{block}\nTesto della prova {number}.")
    return "\n\n".join(blocks)


def test_generate_sends_only_retrieved_evidence():
    llm = FakeChatLlm([dict(REPLY)])
    AnswerGenerator(llm, max_evidence=8).generate(QUESTION, make_evidence(10))

    call = llm.calls[0]
    assert call["user"] == f"Domanda: {QUESTION}\n\nMateriale:\n{material(8)}"
    assert "[S9]" not in call["user"]
    assert "[S10]" not in call["user"]
    assert call["max_tokens"] == ANSWER_MAX_TOKENS
    assert call["model"] is None
    assert call["schema"] == ANSWER_SCHEMA
    assert f"scelta tra: {', '.join(SUGGESTED_SECTIONS)}; altrimenti NONE." in call["system"]
    assert "{sections}" not in call["system"]


def test_generate_never_called_without_material():
    llm = FakeChatLlm([dict(REPLY)])

    with pytest.raises(ValueError, match="no material"):
        AnswerGenerator(llm).generate(QUESTION, [])
    assert llm.calls == []


def test_generate_parses_answer():
    reply = dict(REPLY, answer="  Lo scambio sul posto vale per i condomini.  ")
    reply["suggested_section"] = "La mia scheda"
    llm = FakeChatLlm([reply])

    generated = AnswerGenerator(llm, model=MODEL).generate(QUESTION, make_evidence(3))

    assert generated.text == "Lo scambio sul posto vale per i condomini."
    assert generated.declared_sources == [1, 2, 3]
    assert generated.suggested_section == "La mia scheda"
    assert llm.calls[0]["model"] == MODEL


def test_generate_empty_answer_when_material_insufficient():
    llm = FakeChatLlm([dict(REPLY, answer="  ", suggested_section="NONE")])

    generated = AnswerGenerator(llm).generate(QUESTION, make_evidence(2))

    assert generated.text == ""
    assert generated.suggested_section is None


def test_generate_suggested_section_from_closed_list():
    assert ANSWER_SCHEMA["properties"]["suggested_section"]["enum"] == [
        "NONE",
        "I miei immobili",
        "La mia scheda",
        "Campagne",
        "Profilo",
    ]
    llm = FakeChatLlm([dict(REPLY, suggested_section="NONE")])

    assert AnswerGenerator(llm).generate(QUESTION, make_evidence(1)).suggested_section is None


def test_generate_passes_source_notes():
    llm = FakeChatLlm([dict(REPLY)])
    AnswerGenerator(llm, notes={uuid.UUID(int=2): NOTE}).generate(QUESTION, make_evidence(3))

    assert llm.calls[0]["user"] == (f"Domanda: {QUESTION}\n\nMateriale:\n{material(3, {2: NOTE})}")


def test_generate_rejects_off_schema_reply():
    for reply in (
        dict(REPLY, suggested_section="Impianti"),
        dict(REPLY, answer=["Lo scambio sul posto."]),
        dict(REPLY, answer=None),
        dict(REPLY, show_faqs="sì"),
        {"answer": "y", "suggested_section": "Profilo"},
    ):
        generator = AnswerGenerator(FakeChatLlm([dict(reply)]))
        with pytest.raises(ExternalServiceError) as raised:
            generator.generate(QUESTION, make_evidence(1))
        assert raised.value.service == "llm"


def test_generate_takes_out_citations_and_field_names_written_into_the_text():
    reply = dict(
        REPLY,
        answer="Primo fatto [S2] [1, 3]. Il preventivo vale 45 giorni [4]. show_faqs: true",
    )

    generated = AnswerGenerator(FakeChatLlm([reply])).generate(QUESTION, make_evidence(1))

    assert generated.text == "Primo fatto. Il preventivo vale 45 giorni."


def test_cite_lists_every_evidence_shown_in_the_order_shown():
    evidence = make_evidence(5)
    evidence[1] = dataclasses.replace(evidence[1], summary="Riassunto della prova 2.")
    generated = GeneratedAnswer("Lo scambio sul posto.", [1, 2, 3], None)

    cited = AnswerGenerator(FakeChatLlm(), max_evidence=3).cite(generated, evidence)

    assert cited.text == "Lo scambio sul posto."
    assert [source.n for source in cited.sources] == [1, 2, 3]
    assert [
        (source.chunk_id, source.doc_id, source.document, source.path) for source in cited.sources
    ] == [
        (100 + number, uuid.UUID(int=number), TITLE, ["Capitolo 1", f"Sezione {number}"])
        for number in (1, 2, 3)
    ]
    assert [source.summary for source in cited.sources] == [None, "Riassunto della prova 2.", None]
    assert cited.sources[1].link == "/api/assistant/sources/102"


def test_prompts_carry_no_faq_but_the_link_switch():
    generator = AnswerGenerator(FakeChatLlm())

    assert '"show_faqs"' in generator._system
    assert "{faqs}" not in generator._system
    assert "{faqs}" not in generator._no_material_system
    assert ANSWER_SCHEMA["properties"]["show_faqs"] == {"type": "boolean"}
    assert "show_faqs" not in NO_MATERIAL_SCHEMA["properties"]


def test_generate_reads_the_link_switch():
    llm = FakeChatLlm([dict(REPLY, show_faqs=True)])

    generated = AnswerGenerator(llm).generate(QUESTION, make_evidence(1))

    assert generated.show_faqs is True


def test_answer_without_material_sees_the_question_and_the_faqs_only():
    llm = FakeChatLlm([dict(NO_MATERIAL)])
    generator = AnswerGenerator(llm, model=MODEL)

    answer = generator.answer_without_material(QUESTION)

    assert answer.text == "Non ho trovato una risposta."
    assert answer.in_topic is True
    call = llm.calls[0]
    assert call["user"] == f"Domanda: {QUESTION}"
    assert call["system"] == generator._no_material_system
    assert call["schema"] == NO_MATERIAL_SCHEMA
    assert call["max_tokens"] == NO_MATERIAL_MAX_TOKENS
    assert call["model"] == MODEL


def test_answer_without_material_out_of_scope():
    llm = FakeChatLlm([dict(NO_MATERIAL, topic="OUT_OF_SCOPE")])

    answer = AnswerGenerator(llm).answer_without_material(QUESTION)

    assert answer.in_topic is False


def test_answer_without_material_rejects_off_schema_reply():
    for reply in (
        dict(NO_MATERIAL, topic="ALTRO"),
        dict(NO_MATERIAL, answer=4),
        {"answer": "x"},
    ):
        generator = AnswerGenerator(FakeChatLlm([dict(reply)]))
        with pytest.raises(ExternalServiceError) as raised:
            generator.answer_without_material(QUESTION)
        assert raised.value.service == "llm"


def test_load_source_notes_reads_the_manifest(tmp_path: Path):
    manifest = tmp_path / "kb_manifest.yaml"
    manifest.write_text(
        yaml.dump(
            {
                "version": 1,
                "nodes": [
                    {"id": str(uuid.UUID(int=1)), "kind": "set", "metadata": {}},
                    {"id": str(uuid.UUID(int=2)), "kind": "document", "metadata": {"note": NOTE}},
                    {"id": str(uuid.UUID(int=3)), "kind": "document", "metadata": {}},
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    assert load_source_notes(manifest) == {uuid.UUID(int=2): NOTE}
    notes = load_source_notes()
    assert len(notes) >= 5
    assert all(note.strip() for note in notes.values())


def test_schema_asks_plain_text_with_the_keys_in_alphabetical_order():
    keys = list(ANSWER_SCHEMA["properties"])

    assert keys == ["answer", "show_faqs", "suggested_section"]
    assert keys == sorted(keys)
    assert ANSWER_SCHEMA["required"] == keys
    assert ANSWER_SCHEMA["properties"]["answer"]["type"] == "string"


def test_prompt_asks_no_citation_and_no_other_knowledge():
    system = AnswerGenerator(FakeChatLlm())._system

    assert "cite_chunks" not in system
    assert "Non usare mai altre conoscenze" in system
    assert "l'app elenca tutte le prove sotto la risposta" in system

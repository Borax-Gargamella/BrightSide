r"""The answer the model writes, from the evidence when there is some and generic when not.

`generate` shows the model the question and the material the retrieval found, the best pieces up
to `max_evidence`, and asks for the answer as plain text, the section of the app where the citizen
can go on and whether the link to the FAQs is worth showing because the material is not enough:
whenever the retrieval found something, the model has to answer from it alone, even when it covers
the question only in part. The model writes no citation: `cite` lists every piece of evidence it
was shown under the answer, numbered from 1 in the order it was shown, each with its document, its
headings and its summary, so that the citizen can read all of them. A citation or the name of a
field the model writes into the text anyway is taken out.

`answer_without_material` is asked when the retrieval found nothing: the model sees the question
alone, says that the official contents have no answer and tells whether the question is about
energy at all; the link to the FAQs is always shown then.

The FAQs never go into the prompts: the model only has the `show_faqs` switch, the tool that puts
the link to the FAQs under the answer, the interface being the one that opens them. What the model
answers is checked against the shape it was asked for, the retry on an answer that does not fit
being the connector's business. The notes the manifest keeps on some of its documents go into the
material with the evidence of those documents, the model being asked to pass them on to the
citizen.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path

import yaml

from errors import ExternalServiceError
from external.llm_client_interface import LlmClientInterface
from services.assistant.content_retriever import Evidence
from services.assistant.messages import SUGGESTED_SECTIONS

PROMPTS_DIR = Path(__file__).parent / "prompts"
"""The folder the two Italian prompts are read from, once when the generator is built."""

MANIFEST = Path(__file__).resolve().parents[3] / "knowledge_base" / "kb_manifest.yaml"
"""The manifest of the knowledge base, the one the notes on its documents are read from."""

ANSWER_MAX_TOKENS = 900
"""The longest answer the model may write."""

NO_MATERIAL_MAX_TOKENS = 400
"""The longest answer the model may write when the retrieval found nothing."""

MAX_WORDS = 150
"""The most words the answer may have, the limit the prompt states to the model."""

DOCUMENT = "document"
"""The kind of the manifest nodes that are documents, the only ones that can have a note."""

SEPARATOR = " › "
"""What separates the title of a document from its headings in the material of the model."""

NONE = "NONE"
"""What the model answers for the section when the citizen has nowhere to go on."""

IN_TOPIC, OUT_OF_SCOPE = "IN_TOPIC", "OUT_OF_SCOPE"
"""What the model says of a question it has no material for: about energy, or about other."""

WRITTEN_CITATION = re.compile(r"[ \t]*\[\s*S?\d+(?:\s*,\s*S?\d+)*\s*\]")
"""A citation the model wrote into the text anyway, `[2]`, `[S2]` or `[1, 3]`, taken out."""

KEY_ECHO = re.compile(
    r"[ \t]*\b(?:show_faqs|suggested_section)\b[ \t:=]*[{}\[\]]*[ \t]*(?:true|false)?",
    re.IGNORECASE,
)
"""The name of a field of the shape the model wrote into the text, with its value, taken out."""

SPACE_BEFORE_PUNCTUATION = re.compile(r"[ \t]+([.,;:!?])")
"""The blanks a citation taken out leaves before the punctuation that followed it."""

TYPES = {"string": str, "boolean": bool}
"""The Python type each JSON type of the two shapes stands for."""

ANSWER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["answer", "show_faqs", "suggested_section"],
    "properties": {
        "answer": {"type": "string", "maxLength": 1200},
        "show_faqs": {"type": "boolean"},
        "suggested_section": {"type": "string", "enum": [NONE, *SUGGESTED_SECTIONS]},
    },
}
"""The shape the model answers in: the answer, the link switch and the section. The keys are in
alphabetical order too, so a provider that writes the keys in that order writes the answer first."""

NO_MATERIAL_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["topic", "answer"],
    "properties": {
        "topic": {"type": "string", "enum": [IN_TOPIC, OUT_OF_SCOPE]},
        "answer": {"type": "string", "maxLength": 800},
    },
}
"""The shape the model answers in when the retrieval found nothing."""

NOTE_HEAD = "Nota sul documento:"
"""What the note of a document is written with, above the text it belongs to."""

SOURCE_LINK = "/api/assistant/sources/{id}"
"""Where the citizen reads one source in full: the text, its summary and its document."""


@dataclass(frozen=True)
class CitedSource:
    """One of the sources listed under the answer, as the citizen is shown it.

    Args:
        n: The number the citizen sees, 1 onwards, in the order the model was shown the evidence.
        chunk_id: The row of the index the evidence was cut from.
        doc_id: The document node the content belongs to.
        document: The title of that document.
        path: The headings the content sits under, the outermost first.
        summary: The summary of the chunk, None when the content has none.
    """

    n: int
    chunk_id: int
    doc_id: uuid.UUID
    document: str
    path: list[str]
    summary: str | None = None

    @property
    def link(self) -> str:
        """Where the citizen reads the source in full."""
        return SOURCE_LINK.format(id=self.chunk_id)


@dataclass(frozen=True)
class GeneratedAnswer:
    """What the model answered, before its sources are listed under it.

    Args:
        text: The answer, without citations.
        declared_sources: The numbers of the evidence the model was shown, 1 onwards.
        suggested_section: The section of the app the citizen can go on with, None when the model
            answered `NONE`.
        show_faqs: Whether the model asked for the link to the FAQs, the material not being enough.
    """

    text: str
    declared_sources: list[int]
    suggested_section: str | None
    show_faqs: bool = False


@dataclass(frozen=True)
class NoMaterialAnswer:
    """What the model answered to a question the retrieval found nothing for.

    Args:
        text: The short and generic answer, which says that the official contents have none.
        in_topic: Whether the question is about energy and its services; False when it is about
            something else.
    """

    text: str
    in_topic: bool


@dataclass(frozen=True)
class CitedAnswer:
    """The answer and the sources listed under it.

    Args:
        text: The answer, without citations.
        sources: Every piece of evidence the model was shown, numbered from 1.
    """

    text: str
    sources: list[CitedSource]


def load_source_notes(manifest: Path = MANIFEST) -> dict[uuid.UUID, str]:
    """The note the manifest keeps on each document that has one, by the id of the document.

    Args:
        manifest: The manifest file to read.

    Returns:
        dict: The note of every document that has one; the sets and the root have none, and a
            document without a note is left out.
    """
    data = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
    notes: dict[uuid.UUID, str] = {}
    for node in data.get("nodes", []):
        if node.get("kind") != DOCUMENT:
            continue
        note = (node.get("metadata") or {}).get("note")
        if note:
            notes[uuid.UUID(str(node["id"]))] = note
    return notes


class AnswerGenerator:
    """The service that asks the model for the answer, and gives it back with its sources.

    The generator is built with the notes of the manifest, read once with `load_source_notes`, and
    is asked as many answers as needed: the two prompts are read the once it is built, the first
    filled with the sections of the app the answer may point to.
    Whatever the model answers is checked against the shape it was asked for before being read,
    the retry on an answer that does not fit being the connector's business.

    Args:
        llm: The connector the answer is asked through.
        notes: The note of each document of the knowledge base, by document id.
        model: The model to ask, `LLM_MODEL` when None.
        max_evidence: How many pieces of evidence the model is shown, the best ones.
    """

    def __init__(
        self,
        llm: LlmClientInterface,
        *,
        notes: dict[uuid.UUID, str] | None = None,
        model: str | None = None,
        max_evidence: int = 8,
    ) -> None:
        self._llm = llm
        self._notes = dict(notes or {})
        self._model = model
        self._max_evidence = max_evidence
        self._system = (
            (PROMPTS_DIR / "answer_it.txt")
            .read_text(encoding="utf-8")
            .replace("{sections}", ", ".join(SUGGESTED_SECTIONS))
        )
        self._no_material_system = (PROMPTS_DIR / "no_material_it.txt").read_text(encoding="utf-8")

    def generate(self, question: str, contents: list[Evidence]) -> GeneratedAnswer:
        """Ask the model for the answer, the section and the link to the FAQs.

        Args:
            question: The question of the citizen.
            contents: The evidence the retrieval found, best first; only the first `max_evidence`
                of them are shown to the model.

        Returns:
            GeneratedAnswer: The answer without citations, the numbers of the evidence shown, the
                section the model suggested (None when it answered `NONE`) and whether it asked
                for the link to the FAQs.

        Raises:
            ValueError: There is no material to answer from, `answer_without_material` being the
                one to ask.
            ExternalServiceError: The model answered with something else than what it was asked.
        """
        if not contents:
            raise ValueError("there is no material to answer from")
        answer = self._ask(
            self._system, self._user(question, contents), ANSWER_SCHEMA, ANSWER_MAX_TOKENS
        )
        shown = min(len(contents), self._max_evidence)
        return GeneratedAnswer(
            text=self._clean(answer["answer"]),
            declared_sources=list(range(1, shown + 1)),
            suggested_section=None
            if answer["suggested_section"] == NONE
            else answer["suggested_section"],
            show_faqs=answer["show_faqs"],
        )

    def answer_without_material(self, question: str) -> NoMaterialAnswer:
        """Ask the model for the generic answer to a question the retrieval found nothing for.

        Args:
            question: The question of the citizen.

        Returns:
            NoMaterialAnswer: The answer, and whether the question is about energy.

        Raises:
            ExternalServiceError: The model answered with something else than what it was asked.
        """
        answer = self._ask(
            self._no_material_system,
            f"Domanda: {question}",
            NO_MATERIAL_SCHEMA,
            NO_MATERIAL_MAX_TOKENS,
        )
        return NoMaterialAnswer(
            text=answer["answer"].strip(),
            in_topic=answer["topic"] == IN_TOPIC,
        )

    def cite(self, generated: GeneratedAnswer, contents: list[Evidence]) -> CitedAnswer:
        """The answer with every piece of evidence the model was shown listed under it.

        Args:
            generated: The answer as the model wrote it.
            contents: The evidence the answer was built on, the same the model was given; only the
                first `max_evidence` of them were shown, and only those are listed.

        Returns:
            CitedAnswer: The answer, and one source per piece of evidence shown, numbered from 1
                in the order the model was shown them.
        """
        sources = [
            CitedSource(
                n=number,
                chunk_id=evidence.content_id,
                doc_id=evidence.document_id,
                document=evidence.document_title,
                path=list(evidence.heading_path),
                summary=evidence.summary,
            )
            for number, evidence in enumerate(contents[: self._max_evidence], start=1)
        ]
        return CitedAnswer(text=generated.text, sources=sources)

    def _ask(self, system: str, user: str, schema: dict, max_tokens: int) -> dict:
        """Ask the model, and check the answer against the shape it was asked for.

        Args:
            system: The system message, in Italian.
            user: The user message, the question and the material it is answered from.
            schema: The shape the model is asked to answer in.
            max_tokens: The longest answer the model may write.

        Returns:
            dict: The answer, once every key the shape asks has been found with the right type
                and one of the values it allows.

        Raises:
            ExternalServiceError: The answer does not fit the shape; the retry on a malformed
                answer is the connector's, so what comes back here is the failure itself.
        """
        answer = self._llm.complete_json(
            system, user, schema=schema, max_tokens=max_tokens, model=self._model
        )
        for key in schema["required"]:
            spec = schema["properties"][key]
            value = answer.get(key)
            if not isinstance(value, TYPES[spec["type"]]) or (
                "enum" in spec and value not in spec["enum"]
            ):
                raise ExternalServiceError("llm")
        return answer

    @staticmethod
    def _clean(text: str) -> str:
        """The answer without the citations and the field names the model wrote into it.

        Args:
            text: The answer as the model wrote it.

        Returns:
            str: The same text, without `[k]`, `[S<k>]` and the names of the fields of the shape,
                no blank being left before a punctuation mark.
        """
        text = KEY_ECHO.sub("", WRITTEN_CITATION.sub("", text))
        return SPACE_BEFORE_PUNCTUATION.sub(r"\1", text).strip()

    def _user(self, question: str, contents: list[Evidence]) -> str:
        """The message the model is asked with: the question and the material.

        Args:
            question: The question of the citizen.
            contents: The evidence the answer is built on, only the first `max_evidence` of them.

        Returns:
            str: The question, then the material with the note of each document that has one, the
                blocks separated by an empty line.
        """
        blocks = [self._block(evidence) for evidence in contents[: self._max_evidence]]
        return f"Domanda: {question}\n\nMateriale:\n" + "\n\n".join(blocks)

    def _block(self, evidence: Evidence) -> str:
        """One piece of evidence as the model is shown it, the note of its document included.

        Args:
            evidence: The piece of evidence, with the label it is cited by.

        Returns:
            str: The label, the document and its headings, then the note when the document has
                one, then the text of the evidence.
        """
        block = f"[{evidence.label}] Documento: {evidence.document_title}"
        block += f"{SEPARATOR}{SEPARATOR.join(evidence.heading_path)}"
        note = self._notes.get(evidence.document_id)
        if note:
            block = f"{block}\n{NOTE_HEAD} {note}"
        return f"{block}\n{evidence.text}"

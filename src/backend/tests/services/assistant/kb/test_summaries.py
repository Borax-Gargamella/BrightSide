"""The summaries the agents wrote, read back from the folder and attached to the chunks.

The files are the ones the agents write under `src/knowledge_base/summaries/`, one per document,
and the tests read them from the temporary folder: what a file says is checked as it is read, every
problem being reported at once, and a summary is tied to its chunk by the hash of the text. The
fake connector records every call it gets and answers with the same vector each time, so what the
build asks for is seen: the summaries it sends, the role it asks them for, the titles that go with
them and how many go in one call. The contents are objects that were never saved, no database being
involved.
"""

from pathlib import Path

import pytest

from external.llm_client_interface import LlmClientInterface
from models.knowledge_base_content import KnowledgeBaseContent
from services.assistant.kb.summaries import (
    SummaryError,
    WrittenSummary,
    attach_summaries,
    dump_summaries,
    load_summaries,
)

HASH_A = "a" * 64
"""The hash of the first chunk, 64 hexadecimal characters like every other one."""

HASH_B = "b" * 64
"""The hash of the second chunk."""

HASH_C = "c" * 64
"""The hash of the third chunk."""

VECTOR = [0.1] * 768
"""The vector the fake connector answers with, the one every embedding gets."""

DOCUMENT = "root.c_detrazioni.d_09"
"""The document node the summaries of the tests belong to."""

SUMMARY = "La detrazione del 50 per cento."
"""One line of Italian, the way a summary is written."""


class FakeLlm(LlmClientInterface):
    """The connector of the tests: it answers the same vector and remembers every call it gets."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], str, list[str]]] = []

    def complete(self, question: str, contents: list[str]) -> str:
        raise NotImplementedError

    def complete_json(
        self, system: str, user: str, *, schema: dict, max_tokens: int, model: str | None = None
    ) -> dict:
        raise NotImplementedError

    def embed(
        self,
        texts: list[str],
        *,
        role: str,
        titles: list[str] | None = None,
    ) -> list[list[float]]:
        self.calls.append((list(texts), role, list(titles or [])))
        return [list(VECTOR) for _ in texts]


def content(
    content_hash: str,
    title: str = "Detrazioni",
    topic: str = "Detrazione 50",
    profile: str = "structured",
) -> KnowledgeBaseContent:
    """One chunk of the build, never saved: the hash is what its summary is tied to."""
    return KnowledgeBaseContent(
        title=title,
        topic=topic,
        text="testo del chunk",
        index_profile=profile,
        content_hash=content_hash,
    )


def file_text(document: str, entries: list[tuple[str, str]]) -> str:
    """The text of a file of summaries: the document, then one entry per hash and summary."""
    lines = [f"document: {document}", "summaries:"]
    for content_hash, summary in entries:
        lines += [
            f"  - content_hash: {content_hash}",
            "    heading_path: [Titolo H1, Titolo H2]",
            f"    summary: {summary}",
        ]
    return "\n".join(lines) + "\n"


def written(tmp_path: Path, text: str) -> Path:
    """Writes `text` as the only file of the folder the build reads, and gives the folder back."""
    path = tmp_path / "09.yaml"
    path.write_text(text, encoding="utf-8")
    return tmp_path


ENTRY = f"  - content_hash: {HASH_A}\n    heading_path: []\n    summary: una riga.\n"
"""One entry that reads, the one the broken files below take a field away from."""

BAD_FILES = [
    (
        f"document: {DOCUMENT}\nsummaries:\n  - content_hash: abc\n    heading_path: []\n"
        "    summary: una riga.\n",
        "09.yaml entry 0: content_hash is not 64 hexadecimal characters",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - heading_path: []\n    summary: una riga.\n",
        "09.yaml entry 0: content_hash is missing",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - content_hash: {HASH_A}\n    summary: una riga.\n",
        "09.yaml entry 0: heading_path is missing",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - content_hash: {HASH_A}\n    heading_path: []\n",
        "09.yaml entry 0: summary is missing",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - just a line\n",
        "09.yaml entry 0: the entry is not a mapping",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - content_hash: {HASH_A}\n    heading_path: []\n"
        "    summary:\n",
        "09.yaml entry 0: summary is not one line of text",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - content_hash: {HASH_A}\n    heading_path: []\n"
        '    summary: ""\n',
        "09.yaml entry 0: summary is not one line of text",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - content_hash: {HASH_A}\n    heading_path: []\n"
        '    summary: "una\\nseconda"\n',
        "09.yaml entry 0: summary is not one line of text",
    ),
    (
        f"document: {DOCUMENT}\nsummaries:\n  - content_hash: {HASH_A}\n    heading_path: [1]\n"
        "    summary: una riga.\n",
        "09.yaml entry 0: heading_path is not a list of texts",
    ),
    (
        f"document: []\nsummaries:\n{ENTRY}",
        "09.yaml: the file has a document and a list of summaries",
    ),
    (
        f"document: {DOCUMENT}\nsummaries: [\n",
        "09.yaml: the YAML does not read",
    ),
]
"""The files that do not read: the text of each one and the line the error says about it."""


def test_summary_is_set_for_every_structured_content(tmp_path: Path):
    folder = written(tmp_path, file_text(DOCUMENT, [(HASH_A, SUMMARY)]))
    contents = [content(HASH_A)]
    llm = FakeLlm()

    assert attach_summaries(contents, load_summaries(folder), llm) == []

    assert contents[0].summary == SUMMARY
    assert contents[0].summary_embedding == VECTOR
    assert llm.calls == [([SUMMARY], "document", ["Detrazioni"])]


def test_missing_summary_fails_the_build(tmp_path: Path):
    folder = written(tmp_path, file_text(DOCUMENT, [(HASH_A, SUMMARY)]))
    contents = [
        content(HASH_A),
        content(HASH_B, title="IVA", topic="Aliquota al 10 per cento"),
        content(HASH_C, title="Accise", topic="Accise sull'energia elettrica"),
    ]
    llm = FakeLlm()

    with pytest.raises(SummaryError) as error:
        attach_summaries(contents, load_summaries(folder), llm)

    assert str(error.value).splitlines() == [
        "IVA / Aliquota al 10 per cento: no summary written for " + HASH_B,
        "Accise / Accise sull'energia elettrica: no summary written for " + HASH_C,
    ]
    assert llm.calls == []
    assert [(item.summary, item.summary_embedding) for item in contents] == [(None, None)] * 3


def test_summary_of_changed_chunk_is_not_used(tmp_path: Path):
    folder = written(
        tmp_path,
        file_text(DOCUMENT, [(HASH_A, "La voce come è adesso."), (HASH_B, "La voce di prima.")]),
    )
    contents = [content(HASH_A)]
    llm = FakeLlm()

    assert attach_summaries(contents, load_summaries(folder), llm) == [HASH_B]

    assert contents[0].summary == "La voce come è adesso."
    assert contents[0].summary_embedding == VECTOR
    assert llm.calls == [(["La voce come è adesso."], "document", ["Detrazioni"])]


def test_summary_embedding_uses_embed(tmp_path: Path):
    folder = written(
        tmp_path, file_text(DOCUMENT, [(HASH_A, "uno"), (HASH_B, "due"), (HASH_C, "tre")])
    )
    contents = [
        content(HASH_A, title="Detrazioni"),
        content(HASH_B, title="IVA"),
        content(HASH_C, title="Accise"),
    ]
    llm = FakeLlm()

    assert attach_summaries(contents, load_summaries(folder), llm, batch_size=2) == []

    assert [call[0] for call in llm.calls] == [["uno", "due"], ["tre"]]
    assert [call[1] for call in llm.calls] == ["document", "document"]
    assert [call[2] for call in llm.calls] == [["Detrazioni", "IVA"], ["Accise"]]
    assert [(item.summary, item.summary_embedding) for item in contents] == [
        ("uno", VECTOR),
        ("due", VECTOR),
        ("tre", VECTOR),
    ]


def test_b0_contents_have_no_summary(tmp_path: Path):
    folder = written(tmp_path, file_text(DOCUMENT, [(HASH_A, "Una finestra sul b0.")]))
    contents = [content(HASH_A, profile="b0"), content(HASH_B, profile="b0")]
    llm = FakeLlm()

    assert attach_summaries(contents, load_summaries(folder), llm) == []

    assert [(item.summary, item.summary_embedding) for item in contents] == [(None, None)] * 2
    assert llm.calls == []


def test_load_summaries_reads_every_file(tmp_path: Path):
    folder = written(tmp_path, file_text(DOCUMENT, [(HASH_A, SUMMARY)]))
    (folder / "17a.yaml").write_text(
        file_text("root.c_detrazioni.d_17a", [(HASH_B, "L'IVA sulle detrazioni.")]),
        encoding="utf-8",
    )

    assert [load_summaries(folder)[item] for item in (HASH_A, HASH_B)] == [
        WrittenSummary(DOCUMENT, HASH_A, ["Titolo H1", "Titolo H2"], SUMMARY),
        WrittenSummary(
            "root.c_detrazioni.d_17a", HASH_B, ["Titolo H1", "Titolo H2"], "L'IVA sulle detrazioni."
        ),
    ]
    assert list(load_summaries(folder)) == [HASH_A, HASH_B]


def test_load_summaries_missing_directory_is_empty(tmp_path: Path):
    assert load_summaries(tmp_path / "summaries") == {}


def test_load_summaries_rejects_duplicate_hash(tmp_path: Path):
    folder = written(
        tmp_path, file_text(DOCUMENT, [(HASH_A, "La prima."), (HASH_A, "La seconda.")])
    )
    (folder / "17a.yaml").write_text(file_text(DOCUMENT, [(HASH_A, "La terza.")]), encoding="utf-8")

    with pytest.raises(SummaryError) as error:
        load_summaries(folder)

    assert str(error.value).splitlines() == [
        "09.yaml: " + HASH_A + " is written twice",
        "17a.yaml: " + HASH_A + " is written twice",
    ]


@pytest.mark.parametrize(("text", "problem"), BAD_FILES)
def test_load_summaries_rejects_bad_entries(tmp_path: Path, text: str, problem: str):
    folder = written(tmp_path, text)

    with pytest.raises(SummaryError) as error:
        load_summaries(folder)

    assert str(error.value).splitlines() == [problem]


def test_dump_and_load_round_trip(tmp_path: Path):
    summaries = [
        WrittenSummary(DOCUMENT, HASH_A, ["Titolo H1", "Titolo H2"], SUMMARY),
        WrittenSummary(DOCUMENT, HASH_B, [], "Nessuna sottosezione, il documento è tutto qui."),
    ]

    dump_summaries(tmp_path / "09.yaml", DOCUMENT, summaries)

    lines = (tmp_path / "09.yaml").read_text(encoding="utf-8").splitlines()
    assert lines[0] == f"document: {DOCUMENT}"
    assert lines[1] == "summaries:"
    assert lines[2].startswith("  - content_hash: " + HASH_A)
    assert load_summaries(tmp_path) == {HASH_A: summaries[0], HASH_B: summaries[1]}

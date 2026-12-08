"""The descriptions the generation gives to the nodes that have none.

The tests answer the model with a fake connector that records every call it gets, so what it is
asked and what comes back are both seen: the sample a document is described from, the list of
children a set and the root are described from, the order the nodes are asked in. What the model
answers is taken as it is, and an answer that is empty or too long is refused, the node staying
without a description and the reason going back to the caller.

The nodes the tests describe are the ones of a small manifest: the root, two sets, three documents
whose files are written in the temporary folder.
"""

import uuid
from dataclasses import replace
from pathlib import Path

import pytest

from errors import ExternalServiceError
from external.llm_client_interface import LlmClientInterface
from services.assistant.kb.descriptions import (
    DESCRIPTION_SCHEMA,
    MAX_DESCRIPTION_CHARS,
    MAX_HEADINGS,
    MAX_TOKENS,
    MIN_DESCRIPTION_CHARS,
    SAMPLE_CHARS,
    SET_SYSTEM,
    SYSTEM,
    describe_manifest,
    describe_node,
    document_sample,
)
from services.assistant.kb.manifest import Manifest, Node

FRONT_MATTER = "---\nsource_file: fonti/01_alpha.pdf\npages: 3\n---\n"
"""The front matter the sample of a document leaves out."""

DOCUMENT = (
    FRONT_MATTER + "# One\n\ntext of one\n\n## Two\n\ntext of two\n\n### Three\n\ntext of three\n"
)
"""A document with three headings, one per level, and some text under each."""

ANSWER = "Descrizione data dal modello."
"""What the fake connector answers when the test gives it nothing else."""


class FakeLlm(LlmClientInterface):
    """The connector of the tests: it answers what it is given and remembers every call.

    Args:
        answers: One answer per call, in the order the calls come: an answer of the connector, or
            the error it raises. `ANSWER` is the answer once they are all spent.
    """

    def __init__(self, answers: list[dict | Exception] | None = None) -> None:
        self.answers = list(answers or [])
        self.calls: list[tuple] = []

    def complete(self, question: str, contents: list[str]) -> str:
        raise NotImplementedError

    def complete_json(
        self, system: str, user: str, *, schema: dict, max_tokens: int, model: str | None = None
    ) -> dict:
        self.calls.append((system, user, schema, max_tokens))
        answer = self.answers.pop(0) if self.answers else {"description": ANSWER}
        if isinstance(answer, Exception):
            raise answer
        return answer

    def embed(
        self,
        texts: list[str],
        *,
        role: str,
        titles: list[str] | None = None,
    ) -> list[list[float]]:
        raise NotImplementedError

    @property
    def asked(self) -> list[str]:
        """The first line of every message the connector was sent, in the order of the calls."""
        return [user.split("\n")[0] for _, user, _, _ in self.calls]


def node(kind: str, path: str, **fields) -> Node:
    """One node of a test manifest, with an id made from its path when it has none."""
    fields.setdefault("id", uuid.uuid5(uuid.NAMESPACE_DNS, path))
    fields.setdefault("title", f"title of {path}")
    fields.setdefault("description", "")
    fields.setdefault("description_origin", None)
    fields.setdefault("metadata", {})
    fields.setdefault("file", None)
    return Node(kind=kind, path=path, **fields)


def written(manifest: Manifest, path: str, description: str, origin: str) -> Manifest:
    """`manifest` with the description of one node already written, the rest left as it is."""
    return Manifest(
        nodes=tuple(
            replace(node, description=description, description_origin=origin)
            if node.path == path
            else node
            for node in manifest.nodes
        )
    )


def tree(tmp_path: Path) -> Manifest:
    """The tree the tests describe: the root, two sets, three documents, none described yet.

    The documents are the files the folder of the knowledge base holds, the ones the manifest
    points them at, all written with the same text.

    Args:
        tmp_path: The temporary folder of the test, the folder of the documents.

    Returns:
        Manifest: The nodes, in the order the file writes them.
    """
    for name in ("01_alpha.md", "02_beta.md", "03_gamma.md"):
        (tmp_path / name).write_text(DOCUMENT, encoding="utf-8")
    return Manifest(
        nodes=(
            node("root", "root"),
            node("set", "root.a_x"),
            node(
                "document",
                "root.a_x.d_01",
                file="01_alpha.md",
                metadata={"parts_to_index": "capitolo 1"},
            ),
            node("document", "root.a_x.d_02", file="02_beta.md"),
            node("set", "root.b_y"),
            node("document", "root.b_y.d_03", file="03_gamma.md"),
        )
    )


def test_document_sample_drops_front_matter_and_lists_headings():
    sample = document_sample(DOCUMENT)

    head, body = sample.split("\n\nInizio del testo:\n", 1)
    assert "source_file" not in sample
    assert "pages" not in sample
    assert head.split("\n") == ["Titoli del documento:", "One", "  Two", "    Three"]
    assert body.startswith("# One")
    assert body.endswith("text of three\n")


def test_document_sample_limits_headings_and_text():
    document = (
        FRONT_MATTER
        + "".join(f"## Heading {number}\n\n" for number in range(1, MAX_HEADINGS + 3))
        + "x" * (SAMPLE_CHARS + 50)
    )

    head, body = document_sample(document).split("\n\nInizio del testo:\n", 1)

    lines = head.split("\n")
    assert lines[0] == "Titoli del documento:"
    assert len(lines) == MAX_HEADINGS + 1
    assert lines[1] == "  Heading 1"
    assert lines[-1] == f"  Heading {MAX_HEADINGS}"
    assert f"Heading {MAX_HEADINGS + 1}" not in head
    assert len(body) == SAMPLE_CHARS


def test_describe_node_sends_title_parts_and_sample():
    llm = FakeLlm()
    document = node("document", "root.a_x.d_01", metadata={"parts_to_index": "capitolo 1"})

    assert describe_node(document, "the sample of the file", llm) == ANSWER

    system, user, _, _ = llm.calls[0]
    assert system == SYSTEM
    assert user.split("\n") == [
        "Titolo: title of root.a_x.d_01",
        "Parti presenti nella base: capitolo 1",
        "the sample of the file",
    ]


def test_describe_node_asks_for_the_schema():
    llm = FakeLlm()

    describe_node(node("root", "root"), "the children of the root", llm)
    describe_node(node("set", "root.a_x"), "the children of the set", llm)

    assert DESCRIPTION_SCHEMA["properties"]["description"]["maxLength"] == MAX_DESCRIPTION_CHARS
    assert [call[2] for call in llm.calls] == [DESCRIPTION_SCHEMA, DESCRIPTION_SCHEMA]
    assert [call[3] for call in llm.calls] == [MAX_TOKENS, MAX_TOKENS]
    assert llm.calls[0][1].split("\n") == [
        "Titolo: title of root",
        "the children of the root",
    ]
    assert llm.calls[1][1].split("\n") == [
        "Titolo: title of root.a_x",
        "the children of the set",
    ]


def test_describe_node_uses_the_set_prompt_for_sets_and_root():
    llm = FakeLlm()

    describe_node(node("root", "root"), "the children of the root", llm)
    describe_node(node("set", "root.a_x"), "the children of the set", llm)
    describe_node(node("document", "root.a_x.d_01"), "the sample of the file", llm)

    assert [call[0] for call in llm.calls] == [SET_SYSTEM, SET_SYSTEM, SYSTEM]


def test_description_schema_bounds_the_text():
    field = DESCRIPTION_SCHEMA["properties"]["description"]

    assert field["minLength"] == MIN_DESCRIPTION_CHARS
    assert field["maxLength"] == MAX_DESCRIPTION_CHARS
    assert field["pattern"] == '^[^`"\n]*$'


def test_describe_node_rejects_empty_or_too_long():
    root = node("root", "root")

    assert describe_node(root, "sample", FakeLlm([{"description": f"  {ANSWER}  "}])) == ANSWER
    longest = "x" * MAX_DESCRIPTION_CHARS
    assert describe_node(root, "sample", FakeLlm([{"description": longest}])) == longest

    with pytest.raises(ValueError, match="answered with nothing"):
        describe_node(root, "sample", FakeLlm([{"description": "   "}]))
    with pytest.raises(ValueError, match=str(MAX_DESCRIPTION_CHARS)):
        describe_node(root, "sample", FakeLlm([{"description": longest + "x"}]))


def test_describe_fills_only_missing_descriptions(tmp_path):
    start = written(tree(tmp_path), "root.b_y.d_03", "Written by hand.", "manual")
    llm = FakeLlm()

    described, problems = describe_manifest(start, tmp_path, llm)

    assert problems == []
    assert len(llm.calls) == 5
    assert [item.description for item in described.nodes] == [
        ANSWER,
        ANSWER,
        ANSWER,
        ANSWER,
        ANSWER,
        "Written by hand.",
    ]
    assert described.node("root.b_y.d_03").description_origin == "manual"


def test_describe_marks_generated(tmp_path):
    llm = FakeLlm()

    described, problems = describe_manifest(tree(tmp_path), tmp_path, llm)

    assert problems == []
    assert [(node.description, node.description_origin) for node in described.nodes] == [
        (ANSWER, "generated") for _ in described.nodes
    ]


def test_describe_never_overwrites_approved(tmp_path):
    start = written(
        written(tree(tmp_path), "root.a_x.d_01", "Approved by hand.", "approved"),
        "root.a_x.d_02",
        "Written by hand.",
        "manual",
    )
    llm = FakeLlm()

    described, problems = describe_manifest(start, tmp_path, llm)

    assert problems == []
    assert described.node("root.a_x.d_01").description == "Approved by hand."
    assert described.node("root.a_x.d_01").description_origin == "approved"
    assert described.node("root.a_x.d_02").description == "Written by hand."
    assert described.node("root.a_x.d_02").description_origin == "manual"
    assert llm.asked == [
        "Titolo: title of root.b_y.d_03",
        "Titolo: title of root.a_x",
        "Titolo: title of root.b_y",
        "Titolo: title of root",
    ]


def test_describe_keeps_existing_generated(tmp_path):
    start = written(tree(tmp_path), "root.a_x.d_01", ANSWER, "generated")
    llm = FakeLlm()

    described, problems = describe_manifest(start, tmp_path, llm)

    assert problems == []
    assert described.node("root.a_x.d_01").description == ANSWER
    assert described.node("root.a_x.d_01").description_origin == "generated"
    assert len(llm.calls) == 5


def test_describe_orders_documents_then_sets_then_root(tmp_path):
    start = tree(tmp_path)
    llm = FakeLlm()

    describe_manifest(start, tmp_path, llm)

    assert llm.asked == [
        "Titolo: title of root.a_x.d_01",
        "Titolo: title of root.a_x.d_02",
        "Titolo: title of root.b_y.d_03",
        "Titolo: title of root.a_x",
        "Titolo: title of root.b_y",
        "Titolo: title of root",
    ]


def test_describe_set_sees_children_descriptions(tmp_path):
    start = tree(tmp_path)
    llm = FakeLlm([{"description": f"descrizione {n}"} for n in range(1, 7)])

    describe_manifest(start, tmp_path, llm)

    assert llm.calls[3][1].split("\n")[1:] == [
        "- title of root.a_x.d_01: descrizione 1",
        "- title of root.a_x.d_02: descrizione 2",
    ]
    assert llm.calls[4][1].split("\n")[1:] == ["- title of root.b_y.d_03: descrizione 3"]
    assert llm.calls[5][1].split("\n")[1:] == [
        "- title of root.a_x: descrizione 4",
        "- title of root.b_y: descrizione 5",
    ]


def test_describe_only_given_paths(tmp_path):
    llm = FakeLlm()

    described, problems = describe_manifest(tree(tmp_path), tmp_path, llm, only=["root.a_x.d_02"])

    assert problems == []
    assert llm.asked == ["Titolo: title of root.a_x.d_02"]
    assert described.node("root.a_x.d_02").description == ANSWER
    assert described.node("root.a_x.d_02").description_origin == "generated"
    assert described.node("root.a_x.d_01").description == ""
    assert described.node("root").description == ""


def test_describe_only_given_paths_skips_the_ones_already_written(tmp_path):
    start = written(tree(tmp_path), "root.a_x.d_02", ANSWER, "approved")
    llm = FakeLlm()

    described, problems = describe_manifest(start, tmp_path, llm, only=["root.a_x.d_02"])

    assert problems == []
    assert llm.calls == []
    assert described == start


def test_describe_reports_failures_and_goes_on(tmp_path):
    start = tree(tmp_path)
    failure = ExternalServiceError("llm")
    llm = FakeLlm(
        [
            ValueError("the model answered with nothing"),
            failure,
            {"description": "descrizione tre"},
            {"description": "descrizione quattro"},
            {"description": "descrizione cinque"},
            {"description": "descrizione sei"},
        ]
    )

    described, problems = describe_manifest(start, tmp_path, llm)

    assert problems == [
        "root.a_x.d_01: the model answered with nothing",
        f"root.a_x.d_02: {failure}",
    ]
    assert [(node.description, node.description_origin) for node in described.nodes] == [
        ("descrizione sei", "generated"),
        ("descrizione quattro", "generated"),
        ("", None),
        ("", None),
        ("descrizione cinque", "generated"),
        ("descrizione tre", "generated"),
    ]
    assert llm.calls[3][1].split("\n")[1:] == [
        "- title of root.a_x.d_01",
        "- title of root.a_x.d_02",
    ]

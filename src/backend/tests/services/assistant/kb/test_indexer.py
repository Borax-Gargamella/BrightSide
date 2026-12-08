"""The build of the index: what the DAO is handed over and what the report says back.

The knowledge base of the tests is a manifest with a root, one set and two short documents written
in the temporary folder, and the summaries are the ones the build expects, written with the hash of
the text the build indexes. The DAO is a fake that records the call it gets and can be made to
fail, the connector a fake that records every batch it is asked for and answers with the same
vector each time. The last test runs the whole build on the knowledge base of the repository, the
summaries being written by the test itself.
"""

from pathlib import Path
from uuid import UUID

import pytest

from external.llm_client_interface import LlmClientInterface
from models.index_build import IndexBuild
from models.kb_node import KbNode
from models.kb_section import KbSection
from models.knowledge_base_content import KnowledgeBaseContent
from services.assistant.kb.chunker import chunk_document
from services.assistant.kb.embed_text import build_embed_text, content_hash
from services.assistant.kb.indexer import (
    TEXT_COLUMN_LENGTH,
    IndexBuildError,
    IndexBuildReport,
    KnowledgeBaseIndexer,
)
from services.assistant.kb.manifest import Manifest, Node, load_manifest
from services.assistant.kb.markdown_tree import parse_document
from services.assistant.kb.summaries import SummaryError, WrittenSummary, dump_summaries
from services.assistant.kb.validation import count_tokens
from tests.services.assistant.fakes import SearchlessDao

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base"
"""The folder of the knowledge base of the repository, the manifest and its documents."""

VECTOR = [0.1] * 768
"""The vector the fake connector answers with, the one every embedding gets."""

MODEL = "test-embedding"
"""The embedding model the build is told it used."""

DIM = 768
"""The dimension of the embeddings the build is told it wrote."""

LONG_HEADING = ("beta " * 60).strip()
"""A heading longer than a column of the database, the one `BETA` is named after."""

TRUNCATED = LONG_HEADING[: TEXT_COLUMN_LENGTH - 1] + "…"
"""What the column keeps of a title and of a topic as long as `LONG_HEADING`."""

ROOT = Node(
    id=UUID("0f4c1d2e-3b5a-4c6d-8e9f-0123456789ab"),
    kind="root",
    path="root",
    title="Root of the tests",
    description="",
    description_origin=None,
    metadata={},
    file=None,
)
"""The root of the manifest of the tests, the one node that gets no embedding of its own."""

SET_A = Node(
    id=UUID("1f4c1d2e-3b5a-4c6d-8e9f-0123456789ab"),
    kind="set",
    path="root.a_test",
    title="**Set** of the tests",
    description="The set the two documents of the tests hang under.",
    description_origin="manual",
    metadata={"area": "A"},
    file=None,
)
"""The set the documents of the tests hang under, with the description it is given."""

ALPHA = Node(
    id=UUID("2f4c1d2e-3b5a-4c6d-8e9f-0123456789ab"),
    kind="document",
    path="root.a_test.d_alpha",
    title="**Alpha** document",
    description="The first document of the tests, the one with a preamble and two headings.",
    description_origin="manual",
    metadata={"number": "alpha"},
    file="alpha.md",
)
"""The document with a preamble, a heading and a heading under it."""

BETA = Node(
    id=UUID("3f4c1d2e-3b5a-4c6d-8e9f-0123456789ab"),
    kind="document",
    path="root.a_test.d_beta",
    title=f"**{LONG_HEADING}**",
    description="The second document of the tests, the one with the heading too long for a column.",
    description_origin="manual",
    metadata={"number": "beta"},
    file="beta.md",
)
"""The document whose title and heading are longer than the columns of the database can hold."""

BROKEN = Node(
    id=UUID("4f4c1d2e-3b5a-4c6d-8e9f-0123456789ab"),
    kind="document",
    path="root.a_test.d_broken",
    title="Broken document",
    description="The document the validation stops the build on, with an image that is not there.",
    description_origin="manual",
    metadata={"number": "broken"},
    file="broken.md",
)
"""The document with no heading at all and an image the folder does not have: both block."""

TEXTS = {
    "alpha.md": """An opening paragraph before the first heading, so a preamble is there as well.

# Alpha heading

Prose under the first heading of the document, enough of it to make a chunk on its own.

## Alpha second heading

Prose under the second heading, which hangs under the first one of this document.
""",
    "beta.md": f"""# {LONG_HEADING}

Prose under the long heading of the second document of the knowledge base of the tests.
""",
    "broken.md": f"""{"word " * 700}

![what is missing](images/missing.png)
""",
}
"""The documents of the knowledge base of the tests, by the file the manifest names."""


class FakeDao(SearchlessDao):
    """The DAO of the tests: it records what the build hands over and writes nothing.

    Args:
        error: The error the call raises, None when the build is allowed to write.
    """

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[list, list, list, IndexBuild]] = []

    def replace_index(
        self,
        nodes: list[KbNode],
        sections: list[KbSection],
        contents: list[KnowledgeBaseContent],
        build: IndexBuild,
    ) -> None:
        self.calls.append((nodes, sections, contents, build))
        if self.error is not None:
            raise self.error

    def get_latest_index_build(self) -> IndexBuild | None:
        return None


class FakeLlm(LlmClientInterface):
    """The connector of the tests: it answers the same vector and remembers every call it gets."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], str, list[str] | None]] = []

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
        self.calls.append((list(texts), role, list(titles) if titles is not None else None))
        return [list(VECTOR) for _ in texts]


def written_kb(tmp_path: Path, documents: tuple[Node, ...]) -> Manifest:
    """The knowledge base of the tests: the documents in their folder, the manifest above them.

    Args:
        tmp_path: The folder of the test, the documents being written under `kb`.
        documents: The documents the manifest has, the root and the set always being there too.

    Returns:
        Manifest: The root, the set and the documents, in the order the tests wrote them.
    """
    folder = tmp_path / "kb"
    folder.mkdir()
    for document in documents:
        (folder / str(document.file)).write_text(TEXTS[str(document.file)], encoding="utf-8")
    return Manifest(nodes=(ROOT, SET_A, *documents))


def written_summaries(
    tmp_path: Path,
    manifest: Manifest,
    kb_dir: Path,
    *,
    skip: int | None = None,
    extra: bool = False,
) -> Path:
    """The folder of the summaries, one file per document, pinned to the hash the build computes.

    Args:
        tmp_path: The folder of the test, the summaries being written under `summaries`.
        manifest: The manifest the documents belong to.
        kb_dir: The folder the documents are.
        skip: Which chunk of `BETA` has its summary left out, none when it is None.
        extra: Whether one summary more is written, for a chunk that is not there.

    Returns:
        Path: The folder the build is asked to read the summaries from.
    """
    folder = tmp_path / "summaries"
    folder.mkdir()
    for document in manifest.documents():
        text = (kb_dir / str(document.file)).read_text(encoding="utf-8")
        chunks = chunk_document(parse_document(text), count_tokens)
        written = []
        for number, chunk in enumerate(chunks):
            if document is BETA and number == skip:
                continue
            written.append(
                WrittenSummary(
                    document=document.path,
                    content_hash=content_hash(
                        build_embed_text(document.title, chunk.heading_path, chunk.text)
                    ),
                    heading_path=list(chunk.heading_path),
                    summary=f"summary number {number} of {document.path}.",
                )
            )
        if extra and document is BETA:
            written.append(
                WrittenSummary(
                    document=document.path,
                    content_hash="f" * 64,
                    heading_path=[],
                    summary="a summary of a chunk that is not there.",
                )
            )
        dump_summaries(folder / f"{document.metadata['number']}.yaml", document.path, written)
    return folder


def built(
    tmp_path: Path,
    dao: FakeDao,
    llm: FakeLlm,
    manifest: Manifest,
    kb_dir: Path,
    summaries: Path,
    *,
    batch_size: int = 128,
) -> IndexBuildReport:
    """Run a build of the index and give back what the report says."""
    indexer = KnowledgeBaseIndexer(
        dao, llm, embedding_model=MODEL, embedding_dim=DIM, batch_size=batch_size
    )
    return indexer.build(manifest, kb_dir, summaries)


def rows(dao: FakeDao) -> tuple[list[KbNode], list[KbSection], list[KnowledgeBaseContent]]:
    """What the DAO was handed over: the nodes, the sections and the contents of the build."""
    assert len(dao.calls) == 1, dao.calls
    return dao.calls[0][:3]


def of_profile(contents: list[KnowledgeBaseContent], profile: str) -> list[KnowledgeBaseContent]:
    """The rows of the build of one index profile."""
    return [content for content in contents if content.index_profile == profile]


def test_build_stops_on_blocking_issue(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()

    with pytest.raises(IndexBuildError) as raised:
        built(tmp_path, dao, llm, written_kb(tmp_path, (ALPHA, BROKEN)), tmp_path / "kb", tmp_path)

    assert "broken.md: NO_HEADINGS_OVER_ONE_CHUNK: " in str(raised.value)
    assert "broken.md: MISSING_IMAGE line 3: images/missing.png" in str(raised.value)
    assert llm.calls == []
    assert dao.calls == []


def test_build_embeds_in_batches_of_128(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
        batch_size=2,
    )

    assert (
        KnowledgeBaseIndexer(dao, llm, embedding_model=MODEL, embedding_dim=DIM).batch_size == 128
    )
    assert [role for _, role, _ in llm.calls] == ["document"] * len(llm.calls)
    assert [len(texts) for texts, _, _ in llm.calls] == [2, 2, 2, 2, 1, 2, 2]
    assert [titles for _, _, titles in llm.calls[:3]] == [
        [ALPHA.title, ALPHA.title],
        [ALPHA.title, BETA.title],
        None,
    ]


def test_build_writes_both_profiles(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    report = built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
    )

    nodes, sections, contents = rows(dao)
    structured = of_profile(contents, "structured")
    windows = of_profile(contents, "b0")
    assert (report.documents, report.sections, report.structured, report.b0) == (2, 4, 4, 2)
    assert [len(structured), len(windows)] == [4, 2]
    assert report.tokens["structured"] == sum(row.token_count for row in structured) > 0
    assert report.tokens["b0"] == sum(row.token_count for row in windows) > 0
    assert all(row.section in sections for row in structured)
    assert all(row.section is None for row in windows)
    assert all(row.document_id in {node.id for node in nodes} for row in contents)
    assert all(row.embed_text.startswith("Documento: ") for row in structured)
    assert all(row.content_hash == content_hash(row.embed_text) for row in structured)
    assert report.per_document[str(ALPHA.path)] == {
        "sections": 3,
        "structured": 3,
        "b0": 1,
        "tokens": sum(row.token_count for row in structured[:3] + windows[:1]),
    }
    assert report.warnings == [f"beta.md: LONG_HEADING line 1: {len(LONG_HEADING)} characters"]


def test_build_sets_rad_title_and_topic(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
    )

    nodes, _, contents = rows(dao)
    alpha = [row for row in contents if row.document_id == ALPHA.id]
    beta = [row for row in contents if row.document_id == BETA.id]
    assert {node.title for node in nodes} == {
        "Root of the tests",
        "**Set** of the tests",
        "**Alpha** document",
        f"**{LONG_HEADING}**",
    }
    assert {row.title for row in alpha} == {"Alpha document"}
    assert sorted(row.topic for row in of_profile(alpha, "structured")) == [
        "",
        "Alpha heading",
        "Alpha heading › Alpha second heading",
    ]
    assert {row.title for row in beta} == {TRUNCATED}
    assert {row.topic for row in of_profile(beta, "structured")} == {TRUNCATED}


def test_build_truncates_long_title_and_topic(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
    )

    _, _, contents = rows(dao)
    assert all(len(row.title) <= TEXT_COLUMN_LENGTH for row in contents)
    assert all(len(row.topic) <= TEXT_COLUMN_LENGTH for row in contents)
    assert len(TRUNCATED) == TEXT_COLUMN_LENGTH
    assert any(row.title == TRUNCATED and row.topic == TRUNCATED for row in contents)


def test_build_b0_has_no_prefix_and_no_section(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
    )

    _, _, contents = rows(dao)
    windows = of_profile(contents, "b0")
    assert len(windows) == 2
    assert all(row.section is None and row.topic == "" for row in windows)
    assert all(row.embed_text == row.text for row in windows)
    assert all(not row.text.startswith("Documento:") for row in windows)
    assert all(row.content_hash == content_hash(row.text) for row in windows)


def test_build_embeds_descriptions_of_documents_and_sets(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
    )

    nodes, _, _ = rows(dao)
    described = [call for call in llm.calls if call[0][0].startswith("The ")]
    assert [texts for texts, _, _ in described] == [
        [SET_A.description, ALPHA.description, BETA.description]
    ]
    assert [titles for _, _, titles in described] == [[SET_A.title, ALPHA.title, BETA.title]]
    assert [node.description_embedding for node in nodes if node.path == "root"] == [None]
    assert [node.description_embedding for node in nodes if node.path != "root"] == [VECTOR] * 3


def test_build_records_embedding_model(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    report = built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
    )

    build = dao.calls[0][3]
    assert (report.documents, report.sections, report.structured, report.b0) == (2, 4, 4, 2)
    assert report.tokens == {
        "structured": build.counts["tokens_structured"],
        "b0": build.counts["tokens_b0"],
    }
    assert build.embedding_model == MODEL
    assert build.embedding_dim == DIM
    assert {key: value for key, value in build.counts.items() if not key.startswith("tokens")} == {
        "documents": 2,
        "sections": 4,
        "structured": 4,
        "b0": 2,
        "summaries": 4,
    }
    assert build.counts["tokens_structured"] > 0 and build.counts["tokens_b0"] > 0


def test_build_is_atomic_on_failure(tmp_path: Path) -> None:
    dao, llm = FakeDao(error=RuntimeError("the database refused the writes")), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    with pytest.raises(RuntimeError, match="refused"):
        built(
            tmp_path,
            dao,
            llm,
            manifest,
            tmp_path / "kb",
            written_summaries(tmp_path, manifest, tmp_path / "kb"),
        )

    assert len(dao.calls) == 1
    assert len(llm.calls) > 1


def test_build_fails_on_missing_summary(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    with pytest.raises(SummaryError) as raised:
        built(
            tmp_path,
            dao,
            llm,
            manifest,
            tmp_path / "kb",
            written_summaries(tmp_path, manifest, tmp_path / "kb", skip=0),
        )

    assert "no summary written for" in str(raised.value)
    assert dao.calls == []
    assert all(not text.startswith("summary number") for texts, _, _ in llm.calls for text in texts)


def test_build_reports_unused_summaries(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    report = built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb", extra=True),
    )

    assert report.unused_summaries == ["f" * 64]
    assert dao.calls[0][3].counts["summaries"] == 4
    assert all(
        row.summary and row.summary_embedding == VECTOR
        for row in of_profile(rows(dao)[2], "structured")
    )


def test_build_section_tree_has_parents(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = written_kb(tmp_path, (ALPHA, BETA))

    built(
        tmp_path,
        dao,
        llm,
        manifest,
        tmp_path / "kb",
        written_summaries(tmp_path, manifest, tmp_path / "kb"),
    )

    nodes, sections, _ = rows(dao)
    parents = {node.path: node for node in nodes}
    set_id = parents["root.a_test"].id
    alpha_id = parents["root.a_test.d_alpha"].id
    assert [node.parent_id for node in nodes] == [None, parents["root"].id, set_id, set_id]
    assert ALPHA.id == alpha_id
    alpha = [row for row in sections if row.document_id == alpha_id]
    by_position = {row.position: row for row in alpha}
    body = parse_document(TEXTS["alpha.md"]).body
    assert [row.position for row in alpha] == [0, 1, 2]
    assert [row.parent for row in alpha] == [None, None, by_position[1]]
    assert [(row.level, row.heading) for row in alpha] == [
        (0, ""),
        (1, "Alpha heading"),
        (2, "Alpha second heading"),
    ]
    assert [row.token_count for row in alpha] == [
        count_tokens(body[row.span_start : row.span_end]) for row in alpha
    ]


def test_build_on_the_real_knowledge_base(tmp_path: Path) -> None:
    dao, llm = FakeDao(), FakeLlm()
    manifest = load_manifest(KNOWLEDGE_BASE / "kb_manifest.yaml", KNOWLEDGE_BASE / "kb")

    report = built(
        tmp_path,
        dao,
        llm,
        manifest,
        KNOWLEDGE_BASE / "kb",
        written_summaries(tmp_path, manifest, KNOWLEDGE_BASE / "kb"),
    )

    nodes, sections, contents = rows(dao)
    assert len(nodes) == 44
    assert report.documents == 36
    assert report.structured >= 700
    assert report.sections == len(sections) == 417
    assert report.b0 > 0 and report.tokens["structured"] > 0
    assert all(len(row.title) <= TEXT_COLUMN_LENGTH for row in contents)
    assert all(len(row.topic) <= TEXT_COLUMN_LENGTH for row in contents)
    assert report.unused_summaries == []

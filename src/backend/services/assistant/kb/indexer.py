"""The build that writes the index of the knowledge base (RAG Spec, ingestion steps 1 to 10).

Everything is built in memory and written at the very end, in the one call that replaces the
index: a document that does not pass the validation stops the build and the message lists every
problem of every document at once, and a chunk of the `structured` profile without the summary
written for it stops it the same way, so that a single run shows all that is missing.

The tree of the manifest becomes the nodes, the sections of each document become the sections of
the index, and every document is cut twice: the chunker makes the `structured` profile, the
baseline the `b0` one, which has no section of its own. What a column of the database cannot hold
is cut short, the whole title staying on the node and the whole path on the section.

The embeddings are asked `batch_size` at a time, always for the `document` role: the structured
chunks with the title of their document on top of their text, the `b0` windows with their plain
text and no title, the descriptions of the sets and of the documents on their own, the written
summaries last. What the build logs is the count of what it wrote, never a text of the knowledge
base.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from dao.assistant_dao_interface import AssistantDAOInterface
from external.llm_client_interface import LlmClientInterface
from models.index_build import IndexBuild
from models.kb_node import KbNode
from models.kb_section import KbSection
from models.knowledge_base_content import KnowledgeBaseContent
from services.assistant.kb.baseline import BaselineWindow, baseline_windows
from services.assistant.kb.chunker import ChunkDraft, chunk_document
from services.assistant.kb.embed_text import EMPHASIS, build_embed_text, content_hash
from services.assistant.kb.manifest import Manifest, Node, _parent
from services.assistant.kb.markdown_tree import Section, parse_document
from services.assistant.kb.summaries import STRUCTURED, attach_summaries, load_summaries
from services.assistant.kb.validation import Issue, count_tokens, validate_document

TEXT_COLUMN_LENGTH = 255
"""How many characters the columns of a row hold: the title and the topic are `String(255)`."""

TOPIC_SEPARATOR = " › "
"""What separates one heading of a topic from the next one, the way a citation shows them."""

B0 = "b0"
"""The index profile of the windows of the baseline, the one that has no section of its own."""

BATCH_SIZE = 128
"""How many texts go to the model at a time, the written summaries included."""

ELLIPSIS = "…"
"""What a title or a topic that does not fit into its column is closed with."""

logger = logging.getLogger(__name__)


class IndexBuildError(Exception):
    """The knowledge base cannot be indexed; the message lists every problem. Nothing written."""


@dataclass
class IndexBuildReport:
    """What the build wrote, the counts being all it is allowed to say about the texts.

    Args:
        documents: The documents of the manifest that were cut.
        sections: The sections of those documents, the preamble of each one included.
        structured: The chunks of the `structured` profile.
        b0: The windows of the `b0` profile.
        tokens: The tokens of the chunks and of the windows, by index profile.
        per_document: What each document gave, by the path of its node: `sections`, `structured`,
            `b0` and the `tokens` its chunks and its windows together are worth.
        unused_summaries: The hashes of the summaries that belong to no chunk of the build.
        warnings: The warnings of the validation, one line per problem.
    """

    documents: int
    sections: int
    structured: int
    b0: int
    tokens: dict[str, int]
    per_document: dict[str, dict[str, int]]
    unused_summaries: list[str]
    warnings: list[str]


@dataclass
class _Document:
    """One document of the build: its node, its row and the rows cut from the body it is made of.

    Args:
        node: The node of the manifest, the one with the whole title the texts are written with.
        row: The row of the tree the sections and the chunks of this document hang from.
        sections: The rows of the sections of the document, the preamble first.
        structured: The rows of the chunks the chunker cut from the body.
        windows: The rows of the windows the baseline cut from the body.
    """

    node: Node
    row: KbNode
    sections: list[KbSection]
    structured: list[KnowledgeBaseContent]
    windows: list[KnowledgeBaseContent]


class KnowledgeBaseIndexer:
    """The build that reads the knowledge base and hands the whole index to the DAO.

    Args:
        dao: Where the build is written, in the one transaction it is made of.
        llm: The connector the embeddings are asked for.
        embedding_model: The model the vectors of this build are made with, as its row says.
        embedding_dim: The dimension of the vectors this build writes.
        count_tokens: The counter the sections, the chunks and the windows are counted with.
        batch_size: How many texts go to the model at a time.
    """

    def __init__(
        self,
        dao: AssistantDAOInterface,
        llm: LlmClientInterface,
        *,
        embedding_model: str,
        embedding_dim: int,
        count_tokens: Callable[[str], int] = count_tokens,
        batch_size: int = BATCH_SIZE,
    ) -> None:
        """Keep what a build needs: where to write, whom to ask and how big a batch is."""
        self.dao = dao
        self.llm = llm
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim
        self.count_tokens = count_tokens
        self.batch_size = batch_size

    def build(self, manifest: Manifest, kb_dir: Path, summaries_dir: Path) -> IndexBuildReport:
        """Build the whole index of the knowledge base and write it.

        Args:
            manifest: The tree of the knowledge base, every document it names being a file of
                `kb_dir`.
            kb_dir: The folder the documents are, and the images they point to.
            summaries_dir: The folder the summaries the agents wrote are in.

        Returns:
            IndexBuildReport: What was built, document by document, with the warnings the
                validation gave and the summaries that belong to no chunk.

        Raises:
            IndexBuildError: A document did not pass the validation: the message lists every
                problem of every document, and nothing is asked to the model nor written.
            SummaryError: A chunk of the `structured` profile has no summary written for it, every
                one of them being listed in the message. Nothing is written.
        """
        texts, problems, warnings = self._texts(manifest, kb_dir)
        if problems:
            raise IndexBuildError("\n".join(problems))
        summaries = load_summaries(summaries_dir)

        rows = self._nodes(manifest)
        nodes = [rows[node.path] for node in manifest.nodes]
        documents = [
            self._document(node, rows[node.path], texts[node.path]) for node in manifest.documents()
        ]
        sections = [row for document in documents for row in document.sections]
        structured = [row for document in documents for row in document.structured]
        windows = [row for document in documents for row in document.windows]

        self._embed(structured, self._titles(documents))
        self._embed(windows, None)
        self._descriptions(nodes)

        unused = attach_summaries(structured, summaries, self.llm, batch_size=self.batch_size)

        build = IndexBuild(
            embedding_model=self.embedding_model,
            embedding_dim=self.embedding_dim,
            counts=self._counts(documents, sections, structured, windows),
        )
        self.dao.replace_index(nodes, sections, structured + windows, build)
        logger.info("the index of the knowledge base was built: %s", build.counts)
        return self._report(documents, sections, structured, windows, unused, warnings)

    def _texts(
        self, manifest: Manifest, kb_dir: Path
    ) -> tuple[dict[str, str], list[str], list[str]]:
        """The text of every document of the manifest, and what the validation found on them.

        Args:
            manifest: The tree, every document of which is a file of `kb_dir`.
            kb_dir: The folder the documents are, and the images they point to.

        Returns:
            tuple: The texts by the path of the node they belong to, the blocking problems and the
                warnings, one line each, in the order the manifest writes the documents.
        """
        texts: dict[str, str] = {}
        blocking: list[str] = []
        warnings: list[str] = []
        for node in manifest.documents():
            text = (kb_dir / str(node.file)).read_text(encoding="utf-8")
            texts[node.path] = text
            report = validate_document(text, images_root=kb_dir)
            blocking += [_issue(node.file, issue) for issue in report.blocking]
            warnings += [_issue(node.file, issue) for issue in report.warnings]
        return texts, blocking, warnings

    def _nodes(self, manifest: Manifest) -> dict[str, KbNode]:
        """The rows of the tree, by the path of the node each one was made from.

        Args:
            manifest: The tree, the root first, the sets under it and the documents under a set.

        Returns:
            dict[str, KbNode]: The rows, every one hanging from the row of the node it hangs under.
        """
        ids = {node.path: node.id for node in manifest.nodes}
        return {node.path: _node_row(node, ids.get(_parent(node.path))) for node in manifest.nodes}

    def _document(self, node: Node, row: KbNode, text: str) -> _Document:
        """The rows of one document: its sections, its chunks and its windows of the baseline.

        Args:
            node: The node of the manifest the document is.
            row: The row of the tree the rows of this document hang from.
            text: The text of the document, the validation having read it.

        Returns:
            _Document: The document, with the rows built from its body.
        """
        tree = parse_document(text)
        sections = [
            made for section in tree.sections for made in self._rows(node, tree.body, section, None)
        ]
        by_position = {row.position: row for row in sections}
        return _Document(
            node=node,
            row=row,
            sections=sections,
            structured=[
                self._chunk(node, by_position[draft.section_position], draft)
                for draft in chunk_document(tree, self.count_tokens)
            ],
            windows=[
                self._window(node, window)
                for window in baseline_windows(tree.body, self.count_tokens)
            ],
        )

    def _rows(
        self, node: Node, body: str, section: Section, parent: KbSection | None
    ) -> list[KbSection]:
        """The row of one section and the rows of every section that hangs under it.

        Args:
            node: The node of the manifest the document is.
            body: The body of the document, the text the spans of the sections are counted on.
            section: The section, the preamble of the document being one of them.
            parent: The row of the section this one hangs under, None at the top of the tree.

        Returns:
            list[KbSection]: The row of the section, with the tokens its span is worth, then the
                rows of its children, each one hanging from the row of the section it is under.
        """
        row = KbSection(
            document_id=node.id,
            parent=parent,
            level=section.level,
            heading=section.heading,
            heading_path=list(section.heading_path),
            position=section.position,
            span_start=section.span_start,
            span_end=section.span_end,
            token_count=self.count_tokens(body[section.span_start : section.span_end]),
        )
        rows = [row]
        for child in section.children:
            rows.extend(self._rows(node, body, child, row))
        return rows

    def _chunk(self, node: Node, section: KbSection, draft: ChunkDraft) -> KnowledgeBaseContent:
        """The row of one chunk of the `structured` profile, with the text the model is given.

        Args:
            node: The node of the manifest the document the chunk was cut from is.
            section: The row of the section the chunk comes from.
            draft: The chunk, with its text, its headings, its span and its tokens.

        Returns:
            KnowledgeBaseContent: The row, with the title and the topic the columns can hold, the
            text the embedding was asked with and the hash its summary is pinned to.
        """
        text = build_embed_text(node.title, draft.heading_path, draft.text)
        return KnowledgeBaseContent(
            title=_column(node.title),
            topic=_column(
                TOPIC_SEPARATOR.join(EMPHASIS.sub("", heading) for heading in draft.heading_path)
            ),
            text=draft.text,
            embed_text=text,
            document_id=node.id,
            section=section,
            index_profile=STRUCTURED,
            position=draft.position,
            token_count=draft.token_count,
            span_start=draft.span_start,
            span_end=draft.span_end,
            content_hash=content_hash(text),
        )

    def _window(self, node: Node, window: BaselineWindow) -> KnowledgeBaseContent:
        """The row of one window of the baseline, which has no section and no prefix of its own.

        Args:
            node: The node of the manifest the document the window was cut from is.
            window: The window, with its text, its span and its tokens.

        Returns:
            KnowledgeBaseContent: The row: the text of the window is also the text it is embedded
                with, the topic is empty and no section it belongs to.
        """
        return KnowledgeBaseContent(
            title=_column(node.title),
            topic="",
            text=window.text,
            embed_text=window.text,
            document_id=node.id,
            section=None,
            index_profile=B0,
            position=window.position,
            token_count=window.token_count,
            span_start=window.span_start,
            span_end=window.span_end,
            content_hash=content_hash(window.text),
        )

    def _titles(self, documents: Iterable[_Document]) -> list[str]:
        """The whole title of the document of every chunk, in the order the chunks were built.

        Args:
            documents: The documents of the build, in the order they were cut.

        Returns:
            list[str]: One title for each chunk of each document, the chunks being those the
                chunker cut, the windows of the baseline having no title of their own.
        """
        return [document.node.title for document in documents for _ in document.structured]

    def _embed(self, rows: list[KnowledgeBaseContent], titles: list[str] | None) -> None:
        """Ask the embedding of every row, `batch_size` at a time, and set it on the row.

        Args:
            rows: The rows to embed, in the order they were built; nothing is asked when there is
                none.
            titles: The title of the document of each row, None when the rows have no title.
        """
        for start in range(0, len(rows), self.batch_size):
            batch = rows[start : start + self.batch_size]
            vectors = self.llm.embed(
                [row.embed_text for row in batch],
                role="document",
                titles=None if titles is None else titles[start : start + self.batch_size],
            )
            for row, vector in zip(batch, vectors, strict=True):
                row.embedding = vector

    def _descriptions(self, rows: list[KbNode]) -> None:
        """Ask the embedding of the description of every node of the tree, the root aside.

        Args:
            rows: The rows of the tree, in the order the manifest writes the nodes.
        """
        nodes = [row for row in rows if row.kind != "root"]
        for start in range(0, len(nodes), self.batch_size):
            batch = nodes[start : start + self.batch_size]
            vectors = self.llm.embed(
                [row.description for row in batch],
                role="document",
                titles=[row.title for row in batch],
            )
            for row, vector in zip(batch, vectors, strict=True):
                row.description_embedding = vector

    def _counts(
        self,
        documents: list[_Document],
        sections: list[KbSection],
        structured: list[KnowledgeBaseContent],
        windows: list[KnowledgeBaseContent],
    ) -> dict[str, int]:
        """The counts of the build, the ones the row it leaves in `index_build` keeps.

        Args:
            documents: The documents that were cut.
            sections: The sections of those documents.
            structured: The chunks of the `structured` profile, every one with its summary by now.
            windows: The windows of the `b0` profile.

        Returns:
            dict[str, int]: The counts, under the names the row of the build keeps them under, the
                summaries being the ones that were attached to a chunk of this build.
        """
        return {
            "documents": len(documents),
            "sections": len(sections),
            "structured": len(structured),
            "b0": len(windows),
            "tokens_structured": sum(row.token_count for row in structured),
            "tokens_b0": sum(row.token_count for row in windows),
            "summaries": sum(1 for row in structured if row.summary),
        }

    def _report(
        self,
        documents: list[_Document],
        sections: list[KbSection],
        structured: list[KnowledgeBaseContent],
        windows: list[KnowledgeBaseContent],
        unused: list[str],
        warnings: list[str],
    ) -> IndexBuildReport:
        """The report of what was written, the counts being all it says about the texts.

        Args:
            documents: The documents that were cut.
            sections: The sections of those documents.
            structured: The chunks of the `structured` profile.
            windows: The windows of the `b0` profile.
            unused: The hashes of the summaries that belong to no chunk of the build.
            warnings: The warnings of the validation, one line per problem.

        Returns:
            IndexBuildReport: The counts of the build and what each document gave.
        """
        return IndexBuildReport(
            documents=len(documents),
            sections=len(sections),
            structured=len(structured),
            b0=len(windows),
            tokens={
                "structured": sum(row.token_count for row in structured),
                "b0": sum(row.token_count for row in windows),
            },
            per_document={
                document.node.path: {
                    "sections": len(document.sections),
                    "structured": len(document.structured),
                    "b0": len(document.windows),
                    "tokens": sum(
                        row.token_count for row in document.structured + document.windows
                    ),
                }
                for document in documents
            },
            unused_summaries=unused,
            warnings=warnings,
        )


def _node_row(node: Node, parent: UUID | None) -> KbNode:
    """The row of a node of the manifest, hanging from the node its path says.

    Args:
        node: The node of the manifest.
        parent: The identifier of the node it hangs under, None for the root.

    Returns:
        KbNode: The row, with the whole title and the whole description of the node.
    """
    return KbNode(
        id=node.id,
        kind=node.kind,
        path=node.path,
        parent_id=parent,
        title=node.title,
        description=node.description,
        description_origin=node.description_origin,
        node_metadata=dict(node.metadata),
        file=node.file,
    )


def _column(text: str) -> str:
    """What a column of the database can hold, the emphasis being what does not survive the way.

    Args:
        text: The title or the topic, the way the document writes it.

    Returns:
        str: The text without the Markdown emphasis it is written with, cut short and closed by an
            ellipsis when it is longer than the column can hold.
    """
    plain = EMPHASIS.sub("", text).strip()
    if len(plain) <= TEXT_COLUMN_LENGTH:
        return plain
    return plain[: TEXT_COLUMN_LENGTH - len(ELLIPSIS)] + ELLIPSIS


def _issue(name: str, issue: Issue) -> str:
    """One problem the validation found on a document, written on a line of its own.

    Args:
        name: The file of the document the problem was found on.
        issue: The problem, with the line it refers to when it has one.

    Returns:
        str: The file, the code of the rule and what it found, the line between them when the
            problem has one.
    """
    where = f" line {issue.line}:" if issue.line is not None else ":"
    return f"{name}: {issue.code}{where} {issue.detail}"

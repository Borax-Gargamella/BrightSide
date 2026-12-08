r"""Widen a retrieved window to the whole Markdown blocks it touches (Spec, evidence of B0).

A window of the `b0` baseline is cut on words and stops where its tokens end, so it can begin and
end in the middle of a paragraph, of a list item or of a table row. Before it is handed to the
model the window is widened to the whole blocks it touches: every block of every section of the
tree that overlaps it is taken, and the body between the first and the last of them is the evidence
given back. The window is never dropped on the way: the evidence runs from the earlier of the window
and the first block it touches to the later of the window and the last one, so a window that opens
on a heading keeps the heading it opens on. A chunk of the `structured` profile is already made of
whole blocks and is given back as it is.

The text of the knowledge base cannot be changed (Spec), so what is shown is checked against it
first: a chunk is faithful when its words, the runs of white space aside, stand in that order in the
body of its document, and a window of `b0` when it is the body at its span.

The body of a document is not stored in the database, so the file of the knowledge base is read and
split again, once per file for each expander. When the file is gone, or does not say what was
stored, the stored text is marked as drifted and is not to be shown. A window that touches no block
at all, a heading line being the case, stays exactly as it is.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from services.assistant.kb.markdown_tree import Block, DocumentTree, parse_document

B0 = "b0"
"""The profile of the fixed windows, the only one whose evidence is widened to whole blocks."""

WHITE_SPACE = re.compile(r"\s+")
"""A run of white space, the only thing a faithful chunk may write otherwise than its document."""


@dataclass(frozen=True)
class ExpandedText:
    """The text of one piece of evidence, as it is handed to the model.

    Args:
        text: The text of the evidence, widened to the whole blocks it touched.
        drifted: True when the file is gone or does not say what was stored, the text kept being
            the stored one: such evidence is not to be shown.
    """

    text: str
    drifted: bool


class BlockExpander:
    """Widen the retrieved spans of the documents to the whole Markdown blocks they touch.

    Args:
        kb_dir: The folder the documents of the knowledge base are read from.
    """

    def __init__(self, kb_dir: Path) -> None:
        self._kb_dir = kb_dir
        self._trees: dict[str, DocumentTree | None] = {}
        self._flat: dict[str, str | None] = {}

    def expand(
        self, file: str, profile: str, span_start: int, span_end: int, text: str
    ) -> ExpandedText:
        """The text of one piece of evidence, widened to the whole blocks it touches.

        Args:
            file: The name of the document of the knowledge base the evidence was cut from.
            profile: The profile the evidence was retrieved with, `b0` for the fixed windows.
            span_start: The offset in the body of the document where the evidence begins.
            span_end: The offset in the body of the document where the evidence ends.
            text: The text stored for the evidence, what the body said at that span.

        Returns:
            ExpandedText: The body from the earlier of the window and the first block it touches
                to the later of the window and the last one; the stored text unchanged when the
                profile is not `b0`, drifted when it is not faithful to the file, and when the
                file cannot be read or no longer says what is stored or the span touches no block.
        """
        if profile != B0:
            return ExpandedText(text, not self.is_faithful(file, text))
        tree = self._tree(file)
        if tree is None or tree.body[span_start:span_end] != text:
            return ExpandedText(text, True)
        spans = [
            block.span for block in _blocks(tree) if _touches(block.span, span_start, span_end)
        ]
        if not spans:
            return ExpandedText(text, False)
        start = min([span_start, *(span[0] for span in spans)])
        end = max([span_end, *(span[1] for span in spans)])
        return ExpandedText(tree.body[start:end], False)

    def is_faithful(self, file: str, text: str) -> bool:
        """Whether `text` is written in the document `file` as it is, white space aside.

        Args:
            file: The name of the document of the knowledge base the text was cut from.
            text: The text to show, the one stored for the chunk.

        Returns:
            bool: True when the text is not blank and its words, every run of white space read as
                one space, stand in that order in the body of the document; False when they do
                not or the file cannot be read.
        """
        if file not in self._flat:
            tree = self._tree(file)
            self._flat[file] = None if tree is None else _flatten(tree.body)
        flat = self._flat[file]
        wanted = _flatten(text)
        return flat is not None and bool(wanted) and wanted in flat

    def _tree(self, file: str) -> DocumentTree | None:
        """The tree of `file`, read and split once and kept for the rest of the expander.

        Args:
            file: The name of the document, taken from the folder of the knowledge base.

        Returns:
            DocumentTree | None: The tree of the document, None when the file cannot be read.
        """
        if file not in self._trees:
            self._trees[file] = self._read(file)
        return self._trees[file]

    def _read(self, file: str) -> DocumentTree | None:
        """Read `file` and split it into the tree its blocks sit on.

        Args:
            file: The name of the document, taken from the folder of the knowledge base.

        Returns:
            DocumentTree | None: The tree of the document, None when the file is not there or
                cannot be read at all.
        """
        try:
            return parse_document((self._kb_dir / file).read_text(encoding="utf-8"))
        except OSError:
            return None


def _flatten(text: str) -> str:
    """`text` with every run of white space read as one space, and none at its ends.

    Args:
        text: A text of the knowledge base.

    Returns:
        str: The same words in the same order, one space between them.
    """
    return WHITE_SPACE.sub(" ", text).strip()


def _blocks(tree: DocumentTree) -> Iterator[Block]:
    """Every block of every section of the document, in the order it writes them.

    Args:
        tree: The tree of the document, the headings left out as the tree always leaves them.

    Yields:
        Iterator[Block]: The blocks of all the sections, the preamble included.
    """
    for section in tree.walk():
        yield from section.blocks


def _touches(span: tuple[int, int], start: int, end: int) -> bool:
    """Whether the block sitting at `span` touches the window from `start` to `end`.

    Args:
        span: Where the block sits in the body.
        start: Where the window begins.
        end: Where the window ends.

    Returns:
        bool: True when the block and the window share at least one character.
    """
    return span[0] < end and span[1] > start

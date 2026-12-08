r"""The chunks the sections of a document are cut into (RAG Spec, ingestion step 4).

A section that fits into `MAX_TOKENS` makes one chunk on its own, and a chunk never mixes the
blocks of two sections: only the blocks that hang under a heading go into its chunks, the ones of
the sections under it go into theirs. A bigger section is filled block by block up to
`TARGET_TOKENS`, closing before the block that would take it over, and the chunk that follows takes
back the last block the previous one used; when that block is shorter than `MIN_OVERLAP_TOKENS` it
takes back more of it, never so much as to start the same chunk twice.

A single block that does not fit into `MAX_TOKENS` is cut on its own and its pieces never overlap
each other: the tables by rows, with their header kept on top of every piece, the code by lines,
the prose on sentence boundaries and, when a sentence does not fit either, by words. Images are
left out of the text, and no chunk goes over `MAX_TOKENS`.

The text of a chunk is the text of the blocks it uses, joined by a blank line, each one with the
line ending it has on its own taken off; its span covers the blocks from the first one it uses to
the last one, which is the whole span of a block a piece was cut from.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from services.assistant.kb.markdown_tree import (
    CODE,
    HTML_TABLE,
    IMAGE,
    TABLE,
    Block,
    DocumentTree,
    Section,
)

MAX_TOKENS = 512
"""The biggest a chunk is: a section that fits into it is one chunk on its own."""

TARGET_TOKENS = 384
"""The size a chunk is filled up to when a section does not fit into one chunk on its own."""

MIN_OVERLAP_TOKENS = 32
"""The smallest overlap the next chunk takes back from the last block of the chunk before it."""

BLANK_LINE = "\n\n"
"""What separates two blocks in the text of a chunk."""

GFM_HEADER = 2
"""The lines at the top of a Markdown table, the header and its separator, kept in every piece."""

SENTENCE_END = re.compile(r"[.;][ \t]+|\n+")
"""Where a sentence ends: a `. `, a `; ` or the end of a line, what the prose is cut on."""

WORD = re.compile(r"\S+\s*")
"""A word and the space after it, what a sentence that does not fit either is cut on."""

HTML_TABLE_OPEN = re.compile(r"<table\b[^>]*>", re.IGNORECASE)
"""The tag that opens an HTML table, kept on top of every piece of one."""

HTML_TABLE_CLOSE = re.compile(r"</table\s*>", re.IGNORECASE)
"""The tag that closes an HTML table, kept at the bottom of every piece of one."""

HTML_ROW = re.compile(r"<tr\b.*?(?:</tr>|\Z)", re.IGNORECASE | re.DOTALL)
"""One row of an HTML table, the closing tag included when the row has one."""


@dataclass(frozen=True)
class ChunkDraft:
    """One chunk of a document, with where it was cut from.

    Args:
        section_position: The `Section.position` of the section the chunk comes from.
        heading_path: The `Section.heading_path` of that section.
        position: The order of the chunk in the document, 0-based, across the sections.
        text: The text of the chunk, the blocks it uses joined by a blank line.
        span_start: The offset in the body of the first block the chunk uses.
        span_end: The offset in the body of the end of the last block the chunk uses.
        token_count: The tokens of `text`, counted with the counter the caller gives.
    """

    section_position: int
    heading_path: list[str]
    position: int
    text: str
    span_start: int
    span_end: int
    token_count: int


@dataclass(frozen=True)
class _Piece:
    """One block of a section, or one piece of a block that was too big to stay whole.

    Args:
        text: The text of the piece, the header a table piece carries included.
        span: The span of the whole block the piece was cut from.
        whole: Whether the piece is a whole block, the only kind an overlap takes back.
    """

    text: str
    span: tuple[int, int]
    whole: bool


def chunk_document(tree: DocumentTree, count_tokens: Callable[[str], int]) -> list[ChunkDraft]:
    """Cut the sections of `tree` into the chunks the index wants.

    Args:
        tree: The tree of the document, with the blocks of every section and their spans.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[ChunkDraft]: The chunks, in the order the document writes them, numbered from 0.
            A section with no text of its own makes no chunk.
    """
    drafts: list[ChunkDraft] = []
    for section in tree.walk():
        for group in _groups(_pieces(section, count_tokens), count_tokens):
            text = _join([piece.text for piece in group], BLANK_LINE)
            spans = [piece.span for piece in group]
            drafts.append(
                ChunkDraft(
                    section_position=section.position,
                    heading_path=list(section.heading_path),
                    position=len(drafts),
                    text=text,
                    span_start=min(span[0] for span in spans),
                    span_end=max(span[1] for span in spans),
                    token_count=count_tokens(text),
                )
            )
    return drafts


def _pieces(section: Section, count_tokens: Callable[[str], int]) -> list[_Piece]:
    """The pieces of the blocks of one section, the images left out.

    Args:
        section: The section to cut, the blocks of its children not included.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[_Piece]: One piece for every block of text that fits, more than one for the blocks
            that do not; empty when the section has no text of its own.
    """
    pieces: list[_Piece] = []
    for block in section.blocks:
        if block.kind is IMAGE:
            continue
        if count_tokens(block.text) <= MAX_TOKENS:
            pieces.append(_Piece(block.text, block.span, True))
            continue
        pieces.extend(_Piece(part, block.span, False) for part in _split(block, count_tokens))
    return pieces


def _groups(pieces: list[_Piece], count_tokens: Callable[[str], int]) -> list[list[_Piece]]:
    """The groups of pieces each chunk of one section is made of.

    A section that fits into `MAX_TOKENS` is one group on its own. A bigger one is filled up to
    `TARGET_TOKENS` and closes before the piece that would take it over, unless it holds nothing
    yet; the next one takes the last piece of it back as an overlap, when that piece is a whole
    block and it is not the only piece the group has. The last group of a section has nothing after
    it, so nothing is taken back.

    Args:
        pieces: The pieces of one section, in the order the document writes them.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[list[_Piece]]: The groups, in order, each one no longer than `TARGET_TOKENS` unless a
            single piece does not fit into it.
    """
    if not pieces:
        return []
    if _tokens(pieces, count_tokens) <= MAX_TOKENS:
        return [pieces]
    groups: list[list[_Piece]] = []
    start = 0
    while start < len(pieces):
        group = [pieces[start]]
        while start + len(group) < len(pieces):
            if _tokens([*group, pieces[start + len(group)]], count_tokens) > TARGET_TOKENS:
                break
            group.append(pieces[start + len(group)])
        groups.append(group)
        if start + len(group) >= len(pieces):
            break
        start = _next_start(pieces, start, start + len(group) - 1, count_tokens)
    return groups


def _next_start(
    pieces: list[_Piece], start: int, end: int, count_tokens: Callable[[str], int]
) -> int:
    """Where the group after the one from `start` to `end` begins.

    It begins with the last piece of the group, and further back while the overlap does not reach
    `MIN_OVERLAP_TOKENS`; it never goes back to where the group began, so that a group is never
    made again, and it never takes back a piece cut out of a block.

    Args:
        pieces: The pieces of one section, in the order the document writes them.
        start: The index of the first piece of the group that has just been closed.
        end: The index of the last piece of that group.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        int: The index the next group begins at, always past `start`.
    """
    if end == start or not pieces[end].whole:
        return end + 1
    begin = end
    while begin > start + 1 and _tokens(pieces[begin : end + 1], count_tokens) < MIN_OVERLAP_TOKENS:
        begin -= 1
    return begin


def _split(block: Block, count_tokens: Callable[[str], int]) -> list[str]:
    """The pieces a block that does not fit into a chunk on its own is cut into.

    Args:
        block: The block to cut, one of the kinds the chunker cuts on.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[str]: The pieces, in the order the document writes them, each one no longer than
            `TARGET_TOKENS`; the lists, the quotes and the plain HTML are cut as the prose is.
    """
    if block.kind is TABLE:
        return _split_table(block.text, count_tokens)
    if block.kind is HTML_TABLE:
        return _split_html_table(block.text, count_tokens)
    if block.kind is CODE:
        return _pack(block.text.splitlines(), "\n", count_tokens)
    return _split_prose(block.text, count_tokens)


def _split_table(text: str, count_tokens: Callable[[str], int]) -> list[str]:
    """The pieces a Markdown table is cut into, each one with its header on top.

    Args:
        text: The text of the table, the header and the separator line included.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[str]: The rows, grouped by how many of them fit, the header kept on top of each group.
    """
    lines = text.splitlines()
    return _pack(
        lines[GFM_HEADER:] or [text], "\n", count_tokens, prefix="\n".join(lines[:GFM_HEADER])
    )


def _split_html_table(text: str, count_tokens: Callable[[str], int]) -> list[str]:
    """The pieces an HTML table is cut into, each one a table of its own.

    Args:
        text: The text of the table, the tags that open and close it included.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[str]: The rows, grouped by how many of them fit, the opening tag and the first row on
            top of each group and the closing tag at the bottom of each one.
    """
    rows = [match.group(0) for match in HTML_ROW.finditer(text)]
    opening = HTML_TABLE_OPEN.search(text)
    closing = HTML_TABLE_CLOSE.search(text)
    head = "\n".join([*([opening.group(0)] if opening else []), *rows[:1]])
    return _pack(
        rows[1:] or [text],
        "\n",
        count_tokens,
        prefix=head,
        suffix=closing.group(0) if closing else "",
    )


def _split_prose(text: str, count_tokens: Callable[[str], int]) -> list[str]:
    """The pieces a block of prose is cut into, on the boundaries of its sentences.

    Args:
        text: The text of the block.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[str]: The sentences, grouped by how many of them fit, a sentence that does not fit on
            its own cut by words.
    """
    parts = [part for sentence in _sentences(text) for part in _fit(sentence, count_tokens)]
    return _pack(parts, "", count_tokens)


def _sentences(text: str) -> list[str]:
    """The sentences of `text`, each one with the space that ends it.

    Args:
        text: The text to read.

    Returns:
        list[str]: The sentences, in the order they are written.
    """
    bounds = [0, *(match.end() for match in SENTENCE_END.finditer(text)), len(text)]
    return [text[bounds[index] : bounds[index + 1]] for index in range(len(bounds) - 1)]


def _fit(text: str, count_tokens: Callable[[str], int]) -> list[str]:
    """`text` itself, cut by words when it does not fit into a chunk on its own.

    Args:
        text: One sentence of a block of prose.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[str]: The words of the sentence, grouped by how many of them fit.
    """
    if count_tokens(text) <= TARGET_TOKENS:
        return [text]
    return _pack(WORD.findall(text), "", count_tokens)


def _pack(
    parts: list[str],
    sep: str,
    count_tokens: Callable[[str], int],
    prefix: str = "",
    suffix: str = "",
) -> list[str]:
    """The parts of a block, grouped by how many of them fit into a chunk.

    Args:
        parts: The parts to group, in the order they are written, the empty ones left out.
        sep: What separates two parts inside a piece.
        count_tokens: The counter that counts the tokens of a text.
        prefix: What to put on top of every piece, the header of a table when it has one.
        suffix: What to put at the bottom of every piece, the tag closing a table when it has one.

    Returns:
        list[str]: The pieces, each one no longer than `TARGET_TOKENS` unless a single part does
            not fit into it.
    """
    parts = [part for part in parts if part.strip()]
    pieces: list[str] = []
    current: list[str] = []
    for part in parts:
        if current and count_tokens(_join([prefix, *current, part, suffix], sep)) > TARGET_TOKENS:
            pieces.append(_join([prefix, *current, suffix], sep))
            current = [part]
        else:
            current.append(part)
    if current:
        pieces.append(_join([prefix, *current, suffix], sep))
    return pieces


def _tokens(pieces: Iterable[_Piece], count_tokens: Callable[[str], int]) -> int:
    """How many tokens the chunk made of `pieces` would have.

    Args:
        pieces: The pieces the chunk would be made of.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        int: The tokens of the text of the chunk.
    """
    return count_tokens(_join([piece.text for piece in pieces], BLANK_LINE))


def _join(texts: Iterable[str], sep: str) -> str:
    """The texts, joined by `sep`, each one with the line ending it has on its own taken off.

    Args:
        texts: The texts to join, in the order they go, the empty ones left out.
        sep: What separates two texts.

    Returns:
        str: The texts joined by `sep`.
    """
    return sep.join(text.rstrip("\n") for text in texts if text)

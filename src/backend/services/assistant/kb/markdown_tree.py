r"""The section tree every document of the knowledge base is read as (RAG Spec, ingestion step 2).

The tree is built by the parser of `validation`, never by a regular expression on the text: a `#`
written inside a fenced code block is not a heading, and the front matter is neither a heading nor
part of the body. A section runs from its heading to the next heading of the same or of a
shallower level, the deeper headings are its children, and a level that is skipped leaves the
heading it skips under the parent the document was already on. The text before the first heading,
when there is one, is a section of level 0 with no heading of its own, and it comes first.

A block is a block of the parser at the top of the document: a whole list is one block, and so is a
whole table, an HTML table, a fenced code block, a quote, an image standing alone and any other
block of raw HTML. What sits inside a block belongs to it, a heading written inside a quote
included, and a thematic break is not a block: it holds no text of its own. Every block keeps the
text it has in the body, byte for byte, and the offsets it is read at.

The offsets count the characters of the body, the text without the front matter, and the lines are
counted the way `normalization` counts them, the same the parser counts; a document written with
one line ending only is read as it is written.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from markdown_it.token import Token

from services.assistant.kb.normalization import _LINE_END
from services.assistant.kb.validation import _body, _parser

BlockKind = Literal["paragraph", "list", "table", "html_table", "code", "quote", "image", "html"]
"""What a block is: the kinds the chunker cuts on and the ones it keeps whole."""

PARAGRAPH: BlockKind = "paragraph"
"""A paragraph, the one the document is mostly made of."""

LIST: BlockKind = "list"
"""A whole list, the items and the lists nested inside it included."""

TABLE: BlockKind = "table"
"""A table written in Markdown, the header row included."""

HTML_TABLE: BlockKind = "html_table"
"""A block of raw HTML holding a table: one block, whatever it holds inside."""

CODE: BlockKind = "code"
"""A fenced or an indented code block, where a `#` is not a heading."""

QUOTE: BlockKind = "quote"
"""A quote, everything it holds inside included."""

IMAGE: BlockKind = "image"
"""A block that holds one image and nothing else, the only block that is no text."""

HTML: BlockKind = "html"
"""Any other block of raw HTML."""

BLOCK_KINDS: dict[str, BlockKind] = {
    "paragraph_open": PARAGRAPH,
    "bullet_list_open": LIST,
    "ordered_list_open": LIST,
    "table_open": TABLE,
    "blockquote_open": QUOTE,
    "fence": CODE,
    "code_block": CODE,
    "html_block": HTML,
}
"""The tokens that open a block at the top of the document, and the kind each one opens it as."""

HEADING_OPEN = "heading_open"
"""The token that opens a heading: the only one that opens a section."""

INLINE = "inline"
"""The token that holds the text of the block it sits in, the heading included."""

FRONT_MATTER = "front_matter"
"""The front matter, which the parser reads and the body leaves out."""

IMAGE_TOKENS = ("image", "image_open", "image_close")
"""The tokens an image of Markdown is made of, the opening one counted as the image itself."""

_IMAGE_OPENINGS = ("image", "image_open")
"""The tokens that open an image, the ones counted when a block is judged an image."""

_HTML_TAG = re.compile(r"<[^>]+>")
"""An HTML tag, what an HTML block is stripped of to see whether it holds only an image."""

_HTML_IMAGE = re.compile(r"<img\b", re.IGNORECASE)
"""The opening of an HTML image tag."""

_HTML_TABLE_TAG = re.compile(r"<table\b", re.IGNORECASE)
"""The opening of an HTML table tag, which makes a whole block a table."""


@dataclass(frozen=True)
class Block:
    """One block of the document, the text it has in the body and where it sits.

    Args:
        kind: What kind of block it is.
        text: The text of the block, exactly as it is written in the body.
        span: The offsets in the body the text of the block sits at.
    """

    kind: BlockKind
    text: str
    span: tuple[int, int]


@dataclass
class Section:
    """One section of the document: its heading, the blocks under it and the sections under it.

    Args:
        level: The level of the heading, 0 for the preamble.
        heading: The text of the heading as it is written, the hashes off and the emphasis kept;
            empty for the preamble.
        heading_path: The headings from the top of the document down to this one, empty for the
            preamble.
        position: The order of the section in the document, 0-based, the preamble first.
        span_start: Where the heading begins in the body, 0 for the preamble.
        span_end: Where the last block before the next heading of the same or of a shallower level
            ends; the end of the heading itself when the section has no block at all.
        blocks: The blocks that hang under this heading, the children's ones not included.
        children: The sections of a deeper level that hang under this one.
    """

    level: int
    heading: str
    heading_path: list[str]
    position: int
    span_start: int
    span_end: int
    blocks: list[Block]
    children: list[Section]


@dataclass
class DocumentTree:
    """The sections of a document, and the text they were read from.

    Args:
        body: The document without its front matter, the text every span is counted on.
        sections: The sections at the top, the preamble first when the document has one.
    """

    body: str
    sections: list[Section]

    def walk(self) -> Iterator[Section]:
        """Yield every section of the document, in the order it is written.

        Yields:
            Iterator[Section]: The sections, depth first, each one before its children.
        """
        for section in self.sections:
            yield section
            yield from _walk(section)


@dataclass(frozen=True)
class _Event:
    """One heading or one block, in the order the document writes them.

    Args:
        block: The block, None when the event is a heading.
        level: The level of the heading, 0 for a block.
        heading: The text of the heading, empty for a block.
        span: Where the heading or the block sits in the body.
    """

    block: Block | None
    level: int
    heading: str
    span: tuple[int, int]


def strip_front_matter(text: str) -> str:
    """The document without its front matter: the body the offsets of the tree are counted on.

    Args:
        text: The whole text of the document, front matter included.

    Returns:
        str: The same text from the line the front matter ends on, all of it when there is none.
    """
    return _body(text, _parser().parse(text))


def parse_document(text: str) -> DocumentTree:
    """Read `text` as the tree of its sections, the way the index wants it.

    Args:
        text: The whole text of the document, front matter included.

    Returns:
        DocumentTree: The body without the front matter and the sections it is made of, with the
            blocks of each one and the offsets every block sits at.
    """
    tokens = _parser().parse(text)
    body = _body(text, tokens)
    shift = len(_LINE_END.split(text)) - len(_LINE_END.split(body))
    return DocumentTree(body=body, sections=_tree(_events(tokens, body, shift, _offsets(body))))


def _offsets(body: str) -> list[int]:
    """Where every line of `body` begins, and the end of the body as the last line of them all.

    Args:
        body: The text of the document, front matter removed.

    Returns:
        list[int]: The offset each line begins at, the end of the text last so that the line the
            parser counts after the last one has an offset of its own.
    """
    offsets = [0]
    for match in _LINE_END.finditer(body):
        offsets.append(match.end())
    if offsets[-1] != len(body):
        offsets.append(len(body))
    return offsets


def _events(tokens: list[Token], body: str, shift: int, offsets: list[int]) -> list[_Event]:
    """The headings and the blocks at the top of the document, in the order they are written.

    Args:
        tokens: The tokens the parser read from the whole document, the front matter included.
        body: The text of the document, front matter removed.
        shift: How many lines the front matter takes, which the lines of the tokens count in.
        offsets: Where every line of `body` begins.

    Returns:
        list[_Event]: One event per heading and per block; what the parser reads inside a block is
            part of it, and the front matter is neither.
    """
    events: list[_Event] = []
    for index, token in enumerate(tokens):
        if token.level != 0 or token.map is None or token.type == FRONT_MATTER:
            continue
        start = _offset(offsets, body, token.map[0] - shift)
        end = _offset(offsets, body, token.map[1] - shift)
        span = (start, end)
        if token.type == HEADING_OPEN:
            events.append(_Event(None, int(token.tag[1:]), _heading_text(tokens, index), span))
            continue
        kind = _kind(tokens, index)
        if kind is not None:
            events.append(_Event(Block(kind, body[span[0] : span[1]], span), 0, "", span))
    return events


def _offset(offsets: list[int], body: str, line: int) -> int:
    """The offset the line `line` of `body` begins at.

    Args:
        offsets: Where every line of `body` begins, the end of the text last.
        body: The text of the document, front matter removed.
        line: The line of the token, the lines of the front matter taken away.

    Returns:
        int: The offset the line begins at, the end of the body when the line goes past it.
    """
    return offsets[line] if line < len(offsets) else len(body)


def _heading_text(tokens: list[Token], index: int) -> str:
    """The text a heading says, the hashes off and the emphasis kept as it is written.

    Args:
        tokens: The tokens the parser read from the document.
        index: Where the token of the heading sits among them.

    Returns:
        str: The text of the heading, empty when it has none.
    """
    following = tokens[index + 1] if index + 1 < len(tokens) else None
    return following.content.strip() if following is not None and following.type == INLINE else ""


def _inline_children(tokens: list[Token], index: int) -> list[Token]:
    """The children of the inline that follows the token at `index`, empty when there is none.

    Args:
        tokens: The tokens the parser read from the document.
        index: Where the token of the block sits among them.

    Returns:
        list[Token]: What the inline is made of, empty when the block has no inline in it.
    """
    following = tokens[index + 1] if index + 1 < len(tokens) else None
    return following.children if following is not None and following.type == INLINE else []


def _kind(tokens: list[Token], index: int) -> BlockKind | None:
    """What kind of block the token at `index` opens, None when it opens no block.

    Args:
        tokens: The tokens the parser read from the document.
        index: Where the token sits among them, the one that opens the block.

    Returns:
        BlockKind | None: The kind of the block, None for a heading, for the front matter and for
            what the parser reads inside a block.
    """
    kind = BLOCK_KINDS.get(tokens[index].type)
    if kind is None:
        return None
    content = tokens[index].content
    if kind is PARAGRAPH and _only_an_image(tokens, index):
        return IMAGE
    if kind is HTML and _HTML_TABLE_TAG.search(content):
        return HTML_TABLE
    if kind is HTML and _HTML_IMAGE.search(content) and not _HTML_TAG.sub("", content).strip():
        return IMAGE
    return kind


def _only_an_image(tokens: list[Token], index: int) -> bool:
    """Whether the paragraph the token at `index` opens holds one image and nothing else.

    Args:
        tokens: The tokens the parser read from the document.
        index: Where the token of the paragraph sits among them.

    Returns:
        bool: True when the paragraph holds one image and nothing but the whitespace around it.
    """
    children = _inline_children(tokens, index)
    opened = [child for child in children if child.type in _IMAGE_OPENINGS]
    rest = [child for child in children if child.type not in IMAGE_TOKENS]
    return bool(opened) and all(not child.content.strip() for child in rest)


def _tree(events: list[_Event]) -> list[Section]:
    """The sections at the top of the document, with the ones that hang under them.

    Args:
        events: The headings and the blocks, in the order they are written.

    Returns:
        list[Section]: The sections, each one with the blocks that hang under it and the sections
            of a deeper level, in the order the document writes them.
    """
    roots: list[Section] = []
    created: list[Section] = []
    stack: list[Section] = []
    preamble: Section | None = None
    for event in events:
        if event.block is None:
            while stack and stack[-1].level >= event.level:
                stack.pop()
            parent = stack[-1] if stack else None
            section = Section(
                level=event.level,
                heading=event.heading,
                heading_path=[*(parent.heading_path if parent else []), event.heading],
                position=len(created),
                span_start=event.span[0],
                span_end=event.span[1],
                blocks=[],
                children=[],
            )
            (parent.children if parent else roots).append(section)
            stack.append(section)
            created.append(section)
            continue
        if not stack:
            preamble = preamble or _preamble(roots, created)
            preamble.blocks.append(event.block)
            continue
        stack[-1].blocks.append(event.block)
    for section in roots:
        _close(section)
    return roots


def _preamble(roots: list[Section], created: list[Section]) -> Section:
    """The section of level 0 that holds what comes before the first heading.

    It is made the first time a block is found with no heading above it, and it is the first of
    the sections of the document; a document that opens with its heading has no preamble.

    Args:
        roots: The sections at the top, which the preamble joins.
        created: Every section made so far, which the preamble joins to keep its order.

    Returns:
        Section: The preamble, with no heading of its own and the path left empty.
    """
    preamble = Section(
        level=0,
        heading="",
        heading_path=[],
        position=len(created),
        span_start=0,
        span_end=0,
        blocks=[],
        children=[],
    )
    roots.append(preamble)
    created.append(preamble)
    return preamble


def _close(section: Section) -> int | None:
    """Where the last block of the subtree of `section` ends, None when it has no block at all.

    A section ends where the last block before the next heading of its own level or of a shallower
    one ends, which is the last block of all its subtree; a section with no block at all, and no
    child with one, keeps the end of the line its heading is written on.

    Args:
        section: The section to close, the ones under it already closed.

    Returns:
        int | None: Where the last block under `section` ends, None when there is none.
    """
    ends = [block.span[1] for block in section.blocks]
    ends += [end for child in section.children if (end := _close(child)) is not None]
    if not ends:
        return None
    section.span_end = max(ends)
    return section.span_end


def _walk(section: Section) -> Iterator[Section]:
    """Yield the sections under `section`, each one before its own children.

    Args:
        section: The section to walk.

    Yields:
        Iterator[Section]: The sections under it, in the order the document writes them.
    """
    for child in section.children:
        yield child
        yield from _walk(child)

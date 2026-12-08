"""Validation rules of the knowledge base documents (RAG Spec, ingestion step 1).

Blocking issues stop the index build, warnings are reported only. The front matter is neither a
heading nor part of the counted body, and the headings inside a fenced code block are not
headings: both are properties of the parser, not rules checked on the text.

The counters in `ValidationReport.info` are reported for every document, whatever the rules find.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import tiktoken
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.front_matter import front_matter_plugin

CHUNK_TOKENS = 512
"""Largest body that fits in one chunk when the document has no headings."""

LARGE_SECTION_TOKENS = 4000
"""Largest number of tokens a single leaf section may hold."""

LONG_HEADING_CHARS = 200
"""Longest heading text a document may hold."""

_REMOTE_PREFIXES = ("http://", "https://", "data:")
"""Path prefixes of the images that are not looked for on the disk."""

_HTML_IMG_SRC = re.compile(r"""<img\b[^>]*?\bsrc\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
"""Where an image lives inside a block or an inline of raw HTML."""


@dataclass(frozen=True)
class Issue:
    """One problem found in a document by one rule.

    Args:
        code: The code of the rule that fired.
        line: The 1-based line of the document the issue refers to, None when it refers to the
            whole document.
        detail: What the rule found, written as it is written in the document.
    """

    code: str
    line: int | None
    detail: str


@dataclass
class ValidationReport:
    """What the validation of one document found.

    Args:
        blocking: The issues that stop the index build.
        warnings: The issues that are reported only.
        info: The counters of the document: `tokens` of the body, `headings` and `images`.
    """

    blocking: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    info: dict = field(default_factory=dict)


@functools.lru_cache(maxsize=1)
def _encoding() -> tiktoken.Encoding:
    """The encoding used to count the tokens, loaded once.

    Returns:
        The `cl100k_base` encoding of tiktoken.
    """
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Count the tokens of `text` with the encoding used to chunk the knowledge base.

    Args:
        text: The text to count.

    Returns:
        The number of tokens of `text`.
    """
    return len(_encoding().encode(text))


@functools.lru_cache(maxsize=1)
def _parser() -> MarkdownIt:
    """The parser of the documents: CommonMark, with tables and front matter.

    Returns:
        The `MarkdownIt` parser used by every validation.
    """
    return MarkdownIt("commonmark").enable("table").use(front_matter_plugin)


def _body(text: str, tokens: list[Token]) -> str:
    """The text of the document without its front matter.

    Args:
        text: The whole text of the document.
        tokens: The tokens the parser read from `text`.

    Returns:
        The lines from the end of the front matter on, or all the lines when there is none.
    """
    for token in tokens:
        if token.type == "front_matter" and token.map is not None:
            return "\n".join(text.split("\n")[token.map[1] :])
    return text


def _headings(tokens: list[Token]) -> Iterator[tuple[int, int, str]]:
    """Yield the headings of the document, in the order they are written.

    Args:
        tokens: The tokens the parser read from the document.

    Yields:
        tuple: The 1-based line, the level and the text of every heading.
    """
    for index, token in enumerate(tokens):
        if token.type != "heading_open" or token.map is None:
            continue
        following = tokens[index + 1] if index + 1 < len(tokens) else None
        text = ""
        if following is not None and following.type == "inline":
            text = following.content.strip()
        yield token.map[0] + 1, int(token.tag[1:]), text


def _image_references(tokens: list[Token]) -> Iterator[tuple[str, int]]:
    """Yield the images the document refers to, in the order they are written.

    Both the Markdown images and the ones written inside raw HTML count, fenced code blocks do
    not: the parser gives no image token inside a fence.

    Args:
        tokens: The tokens the parser read from the document.

    Yields:
        tuple: The path as it is written and the 1-based line of every image.
    """
    for token in tokens:
        if token.type == "inline":
            if token.map is None:
                continue
            line = token.map[0] + 1
            for child in token.children or ():
                if child.type == "image":
                    yield str(child.attrs.get("src", "")), line
                elif child.type == "html_inline":
                    for match in _HTML_IMG_SRC.finditer(child.content):
                        yield match.group(1), line
        elif token.type == "html_block" and token.map is not None:
            for match in _HTML_IMG_SRC.finditer(token.content):
                yield match.group(1), token.map[0] + 1 + token.content.count("\n", 0, match.start())


def _check_headings(
    headings: list[tuple[int, int, str]],
    lines: list[str],
    body_tokens: int,
) -> tuple[list[Issue], list[Issue]]:
    """Check the headings: empty ones block, the others may only warn.

    Args:
        headings: The headings of the document, in the order they are written.
        lines: The lines of the whole document, front matter included.
        body_tokens: The tokens of the body, used by the rule on the document without headings.

    Returns:
        tuple: The blocking issues and the warnings, in the order the headings are written.
    """
    blocking: list[Issue] = []
    warnings: list[Issue] = []
    if not headings and body_tokens > CHUNK_TOKENS:
        detail = f"{body_tokens} tokens, no headings"
        blocking.append(Issue("NO_HEADINGS_OVER_ONE_CHUNK", None, detail))
        return blocking, warnings

    ancestors: list[tuple[int, str]] = []
    seen: set[tuple[tuple[str, ...], int, str]] = set()
    previous_level = 0
    for position, (line, level, text) in enumerate(headings):
        while ancestors and ancestors[-1][0] >= level:
            ancestors.pop()
        if not any(character.isalnum() for character in text):
            blocking.append(Issue("EMPTY_HEADING", line, text or "(empty)"))
        if previous_level and level > previous_level + 1:
            warnings.append(Issue("SKIPPED_LEVEL", line, f"H{previous_level} -> H{level}"))
        key = (tuple(name for _, name in ancestors), level, text)
        if key in seen:
            warnings.append(Issue("DUPLICATE_SIBLING", line, text))
        seen.add(key)
        if len(text) > LONG_HEADING_CHARS:
            warnings.append(Issue("LONG_HEADING", line, f"{len(text)} characters"))
        next_level = headings[position + 1][1] if position + 1 < len(headings) else 0
        if next_level <= level:
            end = headings[position + 1][0] - 1 if next_level else None
            tokens = count_tokens("\n".join(lines[line - 1 : end]))
            if tokens > LARGE_SECTION_TOKENS:
                warnings.append(Issue("LARGE_SECTION", line, f"{tokens} tokens"))
        ancestors.append((level, text))
        previous_level = level
    if headings and not any(level == 1 for _, level, _ in headings):
        warnings.append(Issue("NO_H1", None, "no level 1 heading"))
    return blocking, warnings


def validate_document(text: str, images_root: Path) -> ValidationReport:
    """Validate one knowledge base document.

    Args:
        text: The whole text of the document, front matter included.
        images_root: The folder the paths of the images are relative to.

    Returns:
        ValidationReport: What the rules found on `text`.
    """
    tokens = _parser().parse(text)
    body = _body(text, tokens)
    headings = list(_headings(tokens))
    references = list(_image_references(tokens))

    blocking, warnings = _check_headings(headings, text.split("\n"), count_tokens(body))
    for path, line in references:
        if path.startswith(_REMOTE_PREFIXES) or (images_root / path).is_file():
            continue
        blocking.append(Issue("MISSING_IMAGE", line, path))

    return ValidationReport(
        blocking=blocking,
        warnings=warnings,
        info={"tokens": count_tokens(body), "headings": len(headings), "images": len(references)},
    )


def validate_file(path: Path, images_root: Path) -> ValidationReport:
    """Validate one knowledge base document read from the disk.

    Args:
        path: The file to validate.
        images_root: The folder the paths of the images are relative to.

    Returns:
        ValidationReport: What the rules found on the file, or the blocking `NOT_UTF8` issue when
        the bytes are not valid UTF-8.
    """
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return ValidationReport(
            blocking=[Issue("NOT_UTF8", None, path.name)],
            warnings=[],
            info={"tokens": 0, "headings": 0, "images": 0},
        )
    return validate_document(text, images_root)

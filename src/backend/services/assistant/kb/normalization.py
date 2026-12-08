r"""The OCR artefacts the documents are cleaned of before the index is built.

Only the artefacts listed below change: every other byte of the document stays exactly as it is
written, the line endings included, and every change is logged. The rules are:

* `EMPTY_HEADING_TO_PARAGRAPH`: an ATX heading whose text has no letter and no digit is not a
  heading, the marker goes and what is left of the line stays as a paragraph; when nothing is
  left the line becomes empty.
* `LONG_HEADING_TO_PARAGRAPH`: the same treatment for a heading longer than `LONG_HEADING_CHARS`.
* `LATEX_TEXT`: `\underline{\text{x}}` and `\text{x}` become `x`, and no other command does.
* `TABLE_STYLE`: the `style` and `border` attributes of the HTML table tags go.
* `IMAGE_PATH`: an image of the document written in another way becomes `imgs/<doc>/<file>`.

The headings are the ones the parser sees, with the parser of `validation`: a setext heading has
no marker to drop and is left as it is. The other three rules work on the written text and never
touch a fenced or an indented code block; the front matter is not excluded, and in the documents
of the knowledge base it holds no artefact. Applying `normalize` twice gives the same text, with
no change the second time.

The LaTeX rule is decided on the documents themselves: all the 151 occurrences of the two forms
sit inside a `$…$` span, 133 of those spans hold nothing but such forms and plain text and 18
hold real mathematics. A span that holds nothing but the forms and plain text — no other command,
no brace, no subscript — is plain text, so its `$` go with the forms; a span that holds real
mathematics keeps its `$` and only the forms inside it are unwrapped. A `$$…$$` span on a single
line is a span too, and it is the same rule.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from markdown_it.token import Token

from services.assistant.kb.validation import (
    _HTML_IMG_SRC,
    _REMOTE_PREFIXES,
    LONG_HEADING_CHARS,
    _headings,
    _parser,
)

RULE_EMPTY_HEADING_TO_PARAGRAPH = "EMPTY_HEADING_TO_PARAGRAPH"
"""The code of the rule that drops the marker of a heading with no letter and no digit."""

RULE_LONG_HEADING_TO_PARAGRAPH = "LONG_HEADING_TO_PARAGRAPH"
"""The code of the rule that drops the marker of a heading longer than `LONG_HEADING_CHARS`."""

RULE_LATEX_TEXT = "LATEX_TEXT"
r"""The code of the rule that unwraps `\text` and `\underline`."""

RULE_TABLE_STYLE = "TABLE_STYLE"
"""The code of the rule that drops `style` and `border` from the table tags."""

RULE_IMAGE_PATH = "IMAGE_PATH"
"""The code of the rule that writes the images of the document under `imgs/<doc>/`."""

_LINE_END = re.compile(r"\r\n|\r|\n")
"""The endings that end a line, the same the parser counts."""

_ATX_MARKER = re.compile(
    r"(?P<indent> {0,3})(#{1,6})(?:\s+(?P<text>.*?))?(?:\s+(?P<closing>#+))?\s*$"
)
"""The marker of an ATX heading, the text it leaves in the middle and the closing hashes."""

_MATH_SPAN = re.compile(r"(?P<open>\$+)(?P<body>[^$]*)(?P<close>\$+)")
"""A `$…$` or `$$…$$` span written on one line, the dollar signs at the ends included."""

_LATEX_FORM = re.compile(r"\\(?:underline|text)\s*\{(?P<content>[^{}]*)\}")
"""The two LaTeX commands the rule unwraps, while their content holds no other braces."""

_MATH_SYNTAX = re.compile(r"[\\{}^_]")
"""What a `$…$` span may not hold for its dollar signs to go with the forms inside it."""

_TABLE_TAG = re.compile(r"<(/?\s*(?:table|thead|tbody|tr|th|td)\b[^>]*)>", re.IGNORECASE)
"""An HTML table tag, the only tags the style and border attributes are dropped from."""

_STYLE_ATTRIBUTE = re.compile(
    r"""\s+(?:style|border)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", re.IGNORECASE
)
"""A style or border attribute of a table tag, with the whitespace that comes before it."""

_MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\(\s*(?P<path>[^)\s]+)\s*\)")
"""The path of a Markdown image, as it is written between the parentheses."""


@dataclass(frozen=True)
class Change:
    """One artefact that was rewritten, with the line it sits on.

    Args:
        rule: The code of the rule that fired, one of the `RULE_` constants of this module.
        line: The 1-based line of the document where the change was made.
        before: The fragment as it was written, the whole line for the two heading rules.
        after: The same fragment once the rule has done its part.
    """

    rule: str
    line: int
    before: str
    after: str


def normalize(text: str, doc_name: str) -> tuple[str, list[Change]]:
    """Rewrite the OCR artefacts of the document `text`, named `doc_name`.

    Args:
        text: The whole text of the document, front matter included.
        doc_name: The name of the file without its extension: the folder its images live in.

    Returns:
        tuple: The text with the artefacts rewritten, byte for byte identical where no rule fired,
            and the changes made, in the order they are written in the document.
    """
    tokens = _parser().parse(text)
    code = _code_lines(tokens)
    headings = {line - 1: rule for line, _level, rule in _heading_rules(tokens)}

    changes: list[Change] = []
    lines: list[str] = []
    for index, raw in enumerate(_split_lines(text)):
        if index in code:
            lines.append(raw)
            continue
        body, ending = _split_ending(raw)
        number = index + 1
        body = _heading_line(body, number, headings.get(index), changes)
        body = _latex_line(body, number, changes)
        body = _table_line(body, number, changes)
        body = _image_line(body, number, doc_name, changes)
        lines.append(body + ending)
    return "".join(lines), changes


def _split_lines(text: str) -> list[str]:
    """Split `text` into lines with their endings, the way the parser counts them.

    Args:
        text: The whole text of the document.

    Returns:
        list[str]: The lines, each one with the ending it has in the text.
    """
    lines: list[str] = []
    position = 0
    for match in _LINE_END.finditer(text):
        lines.append(text[position : match.end()])
        position = match.end()
    if position < len(text):
        lines.append(text[position:])
    return lines


def _split_ending(line: str) -> tuple[str, str]:
    """Split `line` into what it says and into the ending that ends it.

    Args:
        line: One line of the document, ending included.

    Returns:
        tuple: The text of the line and its ending, empty on the last line of the document.
    """
    match = _LINE_END.search(line)
    if match is None:
        return line, ""
    return line[: match.start()], line[match.start() :]


def _code_lines(tokens: list[Token]) -> set[int]:
    """The lines the parser reads as a fenced or an indented code block.

    Args:
        tokens: The tokens the parser read from the document.

    Returns:
        set[int]: The 0-based lines no rule may touch.
    """
    lines: set[int] = set()
    for token in tokens:
        if token.type in ("fence", "code_block") and token.map is not None:
            lines.update(range(token.map[0], token.map[1]))
    return lines


def _heading_rules(tokens: list[Token]) -> Iterator[tuple[int, str, str]]:
    """Yield the headings that lose their marker, in the order they are written.

    Args:
        tokens: The tokens the parser read from the document.

    Yields:
        tuple: The 1-based line, the level and the text of every heading the rule fires on.
    """
    for line, level, text in _headings(tokens):
        if not any(character.isalnum() for character in text):
            yield line, level, RULE_EMPTY_HEADING_TO_PARAGRAPH
        elif len(text) > LONG_HEADING_CHARS:
            yield line, level, RULE_LONG_HEADING_TO_PARAGRAPH


def _heading_line(line: str, number: int, rule: str | None, changes: list[Change]) -> str:
    """Drop the ATX marker of a heading a rule fired on, keeping what is left of the line.

    A heading written with the underline has no marker to drop and is left as it is, and so is a
    line the marker is not written on.

    Args:
        line: The line of the heading, without its ending.
        number: The 1-based line, for the change that is logged.
        rule: The code of the rule that fired on this heading, None when none did.
        changes: The changes made so far, in the order they are written.

    Returns:
        str: The line without its marker, or `line` itself when nothing has to change.
    """
    if rule is None:
        return line
    match = _ATX_MARKER.match(line)
    if match is None:
        return line
    body = match.group("indent") + (match.group("text") or "")
    if body == line:
        return line
    changes.append(Change(rule, number, line, body))
    return body


def _unwrap(text: str) -> str:
    r"""The text with every `\text{…}` and `\underline{…}` replaced by what it holds.

    Args:
        text: The text to unwrap, the inside of a `$…$` span.

    Returns:
        str: The same text, innermost command first, until nothing is left to unwrap.
    """
    while _LATEX_FORM.search(text):
        text = _LATEX_FORM.sub(lambda match: match.group("content"), text)
    return text


def _latex_line(line: str, number: int, changes: list[Change]) -> str:
    """Unwrap the LaTeX forms written on `line`, the two commands the rule knows about.

    A `$…$` span that holds nothing but those forms and plain text is plain text, and its dollar
    signs go with them; a span that holds real mathematics keeps its dollar signs and only the
    forms inside it are unwrapped.

    Args:
        line: The line to rewrite, without its ending.
        number: The 1-based line, for the changes that are logged.
        changes: The changes made so far, in the order they are written.

    Returns:
        str: The line with the forms unwrapped, or `line` itself when it holds none.
    """
    parts: list[str] = []
    position = 0
    for span in _MATH_SPAN.finditer(line):
        body = span.group("body")
        unwrapped = _unwrap(body)
        if unwrapped == body:
            continue
        parts.append(line[position : span.start()])
        if _MATH_SYNTAX.search(unwrapped):
            for form in _LATEX_FORM.finditer(body):
                content = _unwrap(form.group("content"))
                changes.append(Change(RULE_LATEX_TEXT, number, form.group(0), content))
            parts.append(f"{span.group('open')}{unwrapped}{span.group('close')}")
        else:
            changes.append(Change(RULE_LATEX_TEXT, number, span.group(0), unwrapped))
            parts.append(unwrapped)
        position = span.end()
    if not parts:
        return line
    parts.append(line[position:])
    return "".join(parts)


def _table_line(line: str, number: int, changes: list[Change]) -> str:
    """Drop the style and border attributes of the table tags written on `line`.

    Args:
        line: The line to rewrite, without its ending.
        number: The 1-based line, for the changes that are logged.
        changes: The changes made so far, in the order they are written.

    Returns:
        str: The line with the tags without those attributes, or `line` itself when none has one.
    """
    parts: list[str] = []
    position = 0
    for tag in _TABLE_TAG.finditer(line):
        cleaned = f"<{_STYLE_ATTRIBUTE.sub('', tag.group(1))}>"
        if cleaned == tag.group(0):
            continue
        parts.append(line[position : tag.start()])
        parts.append(cleaned)
        changes.append(Change(RULE_TABLE_STYLE, number, tag.group(0), cleaned))
        position = tag.end()
    if not parts:
        return line
    parts.append(line[position:])
    return "".join(parts)


def _image_line(line: str, number: int, doc_name: str, changes: list[Change]) -> str:
    """Write the images of the document under `imgs/<doc>/`, the way the copy keeps them.

    Args:
        line: The line to rewrite, without its ending.
        number: The 1-based line, for the changes that are logged.
        doc_name: The name of this document without its extension.
        changes: The changes made so far, in the order they are written.

    Returns:
        str: The line with the paths rewritten, or `line` itself when no path points here.
    """
    matches = sorted(
        (found for pattern in (_MARKDOWN_IMAGE, _HTML_IMG_SRC) for found in pattern.finditer(line)),
        key=lambda match: match.start(),
    )
    parts: list[str] = []
    position = 0
    for match in matches:
        path = match.group(1)
        target = _image_target(path, doc_name)
        if target == path:
            continue
        parts.append(line[position : match.start(1)])
        parts.append(target)
        changes.append(Change(RULE_IMAGE_PATH, number, path, target))
        position = match.end(1)
    if not parts:
        return line
    parts.append(line[position:])
    return "".join(parts)


def _image_target(path: str, doc_name: str) -> str:
    """The path `path` should have: this document's file under `imgs/<doc>/`.

    Args:
        path: The path of the image, as it is written in the document.
        doc_name: The name of this document without its extension.

    Returns:
        str: `imgs/<doc_name>/<file>` when `path` points at the images of this document in another
            way, and `path` itself when it already has that form or is a remote one.
    """
    if path.startswith(_REMOTE_PREFIXES):
        return path
    normalized = path.replace("\\", "/").removeprefix("./")
    target = f"imgs/{doc_name}/{normalized.rsplit('/', 1)[-1]}"
    if normalized == target or normalized.endswith(f"/{target}"):
        return target
    return path

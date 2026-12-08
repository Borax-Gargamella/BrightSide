r"""The parts of a document the assistant keeps, chosen by the rules written for it.

The engine never rewrites what it keeps: the lines it gives back are the same bytes, in the same
order, with the line endings the input has. What it takes away is reported, part by part, with the
reference of the rule that took it away, and so is every rule that matched nothing. The front
matter is always kept and is never a block for the rules, so it is never a part of the report.

A document may be excluded from the knowledge base as a whole; the reason says why, like a rule's
reference. Reading the reason is all this does: the exclusion is applied by the preparation, not by
the selection here.

A block of a document may also be written back by hand as Markdown: its rule names a file of the
`rewrites` folder that stands next to the file of the rules, and reading that file is all this does
for it, the words it has to have being the ones of the block but for the differences the rule lists.

The blocks are the top-level blocks the parser sees, the same parser `validation` uses, with the
line ranges the parser gives them; when two blocks share a line, as a lazy continuation does, that
line is written once. The path of a block is the text of the headings it sits under, plus its own
text when it is a heading, and a rule prefix matches it element by element, on the text with the
whitespace collapsed and the letters casefolded.

What a keep rule selects is kept, what a drop rule selects is not, and a drop rule wins; the noise
goes too. The headings above a part that stays come back, the heading line only, unless a drop rule
or a noise rule took the heading away as well. Two blocks that go together, with nothing but blank
lines between them, are reported as one part; where something was taken away, one blank line goes
in the place of what was there.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml

from services.assistant.kb.structure import (
    EMPTY,
    Correction,
    Difference,
    LevelRule,
    Rewrite,
    Structure,
    Title,
)
from services.assistant.kb.validation import _parser

WHOLE = "whole"
"""The reason of a part that stays because the document has nothing to take away."""

ANCESTOR = "ancestor"
"""The reason of a heading that stays because a part under it stays."""

NOT_SELECTED = "not_selected"
"""The reason of a part no keep rule selected."""

TOC = "toc"
"""The reason of a part dropped as a table of contents."""

REPEATED_LINE = "repeated_line"
"""The reason of a part dropped as a page header or footer."""

FRONT_PAGE = "front_page"
"""The reason of a part that sits before the first heading."""

DOCUMENTS_KEY = "documents"
"""The key the rules of every document are written under."""

DOCUMENT_KEYS = frozenset(
    {"keep", "drop", "noise", "exclude", "levels", "corrections", "title", "rewrites"}
)
"""The keys an entry of the file may have."""

RULE_KEYS = frozenset({"ref", "heading", "range", "within"})
"""The keys a rule may have."""

LEVEL_RULE_KEYS = frozenset({"ref", "level", "line", "text", "match"})
"""The keys a rule that changes the level of a line may have."""

CORRECTION_KEYS = frozenset({"ref", "line", "before", "after", "count"})
"""The keys a rule that corrects what the OCR read wrong may have."""

MIN_COUNT = 1
"""How many times the text of a correction has to be written on its line when the rule says none."""

TITLE_KEYS = frozenset({"ref", "line", "text", "add"})
"""The keys the title of the act may have."""

CORRECTION_REFS = ("PDF p. ", "pagina ")
"""What the reference of a correction starts with: the place of the original it was checked on."""

DIFFERENCE_REFS = (*CORRECTION_REFS, "struttura: ")
"""What the reference of a difference of a rewrite starts with, the structure added to the two."""

REWRITES_FOLDER = "rewrites"
"""The folder next to the file of the rules, where the blocks written back by hand are kept."""

REWRITE_KEYS = frozenset({"start", "end", "file", "ref", "differences"})
"""The keys a rule that writes a block of the document back as Markdown may have."""

DIFFERENCE_KEYS = frozenset({"before", "after", "ref"})
"""The keys a difference a rewrite lists between its block and the original may have."""

MIN_LINE = 1
"""The first line of the document, the lowest one a rewrite may start or end on."""

RANGE_KEYS = frozenset({"from", "to"})
"""The keys a range selector may have."""

NOISE_KEYS = frozenset({"drop_toc", "drop_repeated_lines", "drop_front_page"})
"""The keys the noise entry may have."""

TOC_HEADINGS = frozenset({"indice", "sommario"})
"""The headings a table of contents opens with, compared casefolded and without the punctuation."""

DOT_LEADER = re.compile(r"\.{4,}\s*\d+\s*$")
"""A line of a table of contents: a row of dots and the page it leads to."""

TRAILING_PUNCTUATION = re.compile(r"[\s.!?;:]+$")
"""What the word a heading is made of may have after it."""

LINE_END = re.compile(r"\r\n|\r|\n")
"""The endings that end a line, the same the parser counts."""

WHITESPACE = re.compile(r"\s+")
"""The whitespace collapsed before two texts are compared."""


@dataclass(frozen=True)
class Rule:
    """One rule of a document: what it selects, and the reference it comes from.

    Args:
        kind: `keep` or `drop`.
        ref: The text quoted from the reference sources document, never empty.
        heading: The heading path the rule selects, as a prefix, or None when it is a range.
        range_from: The text of the block the range starts at, or None when it is a heading.
        range_to: The text of the block the range stops before, None when it goes to the end.
        within: The heading path the anchor search is limited to, only meaningful with a range.
    """

    kind: Literal["keep", "drop"]
    ref: str
    heading: tuple[str, ...] | None
    range_from: str | None
    range_to: str | None
    within: tuple[str, ...] | None


@dataclass(frozen=True)
class Noise:
    """What is noise everywhere in a document, not only in one of its parts.

    Args:
        drop_toc: Whether a table of contents is dropped, heading and section, together with the
            paragraphs and the tables whose lines are mostly rows of dots with a page number.
        min_repeats: How many times a paragraph of a single line has to be written the same way to
            be a page header or a footer, None when those lines stay.
        drop_front_page: Whether everything written before the first heading is dropped.
    """

    drop_toc: bool = False
    min_repeats: int | None = None
    drop_front_page: bool = False


@dataclass(frozen=True)
class DocumentScope:
    """The rules written for one document.

    Args:
        keep: The rules that select what the document keeps, in the order they are written.
        drop: The rules that take parts away, the ones that win over the keep rules.
        noise: The noise dropped from the whole document.
        exclude: The reason the document is left out of the knowledge base as a whole, the
            reference it comes from, or None when the document is part of it.
        structure: The rules that change the heading tree and correct what the OCR read wrong, the
            ones read from `levels`, `corrections`, `title` and `rewrites`.
    """

    keep: tuple[Rule, ...]
    drop: tuple[Rule, ...]
    noise: Noise
    exclude: str | None = None
    structure: Structure = EMPTY


@dataclass(frozen=True)
class Part:
    """One part of a document, the blocks that go together, with the reason they go together.

    Args:
        heading_path: The path of the first block of the part: the headings above it, plus its own
            text when it is a heading itself.
        start_line: The 1-based line the part starts on.
        end_line: The 1-based line the part ends on, included.
        reason: The reference of the rule that decided, or one of the codes of this module.
    """

    heading_path: tuple[str, ...]
    start_line: int
    end_line: int
    reason: str


@dataclass
class ScopeResult:
    """What is left of a document once the rules have done their part.

    Args:
        text: The lines that stay, as they are written, with the line endings of the input and one
            blank line where something was taken away.
        kept: The parts that stay, in the order they are written.
        dropped: The parts that do not, in the order they are written.
        unmatched_rules: The rules that selected no block, the keep ones first.
        whole: Whether nothing was taken away.
    """

    text: str
    kept: list[Part]
    dropped: list[Part]
    unmatched_rules: list[Rule]
    whole: bool


@dataclass(frozen=True)
class _Block:
    """One top-level block of the document, with the headings it sits under.

    Args:
        kind: The kind the parser read: `heading`, `paragraph`, `table` and the others.
        level: The level of a heading, 0 for every other block.
        start: The 1-based line the block starts on.
        end: The 1-based line the block ends on, included.
        text: The source lines of the block, endings included.
        path: The texts of the headings above it, plus its own text when it is a heading.
        ancestors: The positions in the block list of the headings above it.
        heading: The text of the heading, empty for every other block.
    """

    kind: str
    level: int
    start: int
    end: int
    text: str
    path: tuple[str, ...]
    ancestors: tuple[int, ...]
    heading: str


def load_scope(path: Path) -> dict[str, DocumentScope]:
    """Read the rules of every document from the YAML file `path`.

    Every rule has a `ref` and exactly one selector, a `heading` prefix or a `range` of anchors,
    and no other key. An entry may list `keep`, `drop`, `noise` and `exclude`, and may list none
    of them. The blocks a rewrite writes back are read from the `rewrites` folder that stands next
    to the file of the rules, and the text they carry is the text of those files.

    Args:
        path: The file the rules are written in.

    Returns:
        dict[str, DocumentScope]: The rules of every document, by file name.

    Raises:
        ValueError: When a rule has no reference, both selectors, neither, or a key this does not
            know, when an entry has a key this does not know, when the exclusion of an entry is
            not a non-empty text, and when a rewrite names a file that is not there. The document
            and the rule are named in the message.
    """
    documents = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get(DOCUMENTS_KEY) or {}
    folder = path.parent / REWRITES_FOLDER
    return {name: _document(name, entry or {}, folder) for name, entry in documents.items()}


def _document(name: str, entry: dict, folder: Path) -> DocumentScope:
    """The rules of one document, read from its entry.

    Args:
        name: The name of the file the rules are written for, the one the error names.
        entry: The entry of the document, with `keep`, `drop`, `noise`, `exclude`, `levels`,
            `corrections`, `title` and `rewrites`.
        folder: The `rewrites` folder that stands next to the file of the rules, where the blocks
            written back by hand are kept.

    Returns:
        DocumentScope: The rules of the document.

    Raises:
        ValueError: When the entry or one of its rules has a key this does not know, when the entry
            says the document is excluded with no reason, and when one of the structure rules is
            missing something it cannot do without. See `_level_rule`, `_correction`, `_title` and
            `_rewrite`.
    """
    _known(name, entry, DOCUMENT_KEYS)
    noise = entry.get("noise") or {}
    _known(name, noise, NOISE_KEYS)
    repeated = noise.get("drop_repeated_lines") or {}
    return DocumentScope(
        keep=tuple(
            _rule("keep", name, index, rule) for index, rule in enumerate(entry.get("keep") or ())
        ),
        drop=tuple(
            _rule("drop", name, index, rule) for index, rule in enumerate(entry.get("drop") or ())
        ),
        noise=Noise(
            drop_toc=bool(noise.get("drop_toc", False)),
            min_repeats=repeated.get("min_repeats") if repeated else None,
            drop_front_page=bool(noise.get("drop_front_page", False)),
        ),
        exclude=_exclude(name, entry),
        structure=_structure(name, entry, folder),
    )


def _structure(name: str, entry: dict, folder: Path) -> Structure:
    """The rules that change the heading tree, correct what the OCR read wrong and rewrite blocks.

    Args:
        name: The name of the file the rules are written for, the one the error names.
        entry: The entry of the document, with `levels`, `corrections`, `title` and `rewrites`.
        folder: The `rewrites` folder that stands next to the file of the rules.

    Returns:
        Structure: The rules of the document, in the order they are written.

    Raises:
        ValueError: When one of the four is missing something it cannot do without, the document
            and the rule being named in the message.
    """
    return Structure(
        levels=tuple(
            _level_rule(name, index, rule) for index, rule in enumerate(entry.get("levels") or ())
        ),
        corrections=tuple(
            _correction(name, index, rule)
            for index, rule in enumerate(entry.get("corrections") or ())
        ),
        title=_title(name, entry.get("title")),
        rewrites=tuple(
            _rewrite(name, index, rule, folder)
            for index, rule in enumerate(entry.get("rewrites") or ())
        ),
    )


def _level_rule(name: str, index: int, rule: dict) -> LevelRule:
    """One rule that changes the level of a line, checked before it is used.

    Args:
        name: The name of the file the rule is written for.
        index: The position of the rule in its list, the one the error names.
        rule: The rule as it is written in the file.

    Returns:
        LevelRule: The rule, with its addressing filled in.

    Raises:
        ValueError: When the reference is missing, when the rule has both an addressing and when it
            has neither, when the line it names has no text to check the line against, when the
            level is not one of the six and the paragraph, and when the pattern does not compile.
    """
    _known(name, rule, LEVEL_RULE_KEYS, index)
    ref = _ref(name, index, rule)
    level = rule.get("level")
    if not isinstance(level, int) or not 0 <= level <= 6:
        raise ValueError(f"{name}: level rule {index} has a level outside 0 to 6")
    line, text, pattern = rule.get("line"), rule.get("text"), rule.get("match")
    if line is not None and pattern is not None:
        raise ValueError(f"{name}: level rule {index} has both a line and a pattern")
    if line is None and pattern is None:
        raise ValueError(f"{name}: level rule {index} has neither a line nor a pattern")
    if line is not None and not str(text or "").strip():
        raise ValueError(f"{name}: level rule {index} has a line with no text to check")
    if pattern is not None:
        _compiles(name, f"level rule {index}", str(pattern))
    return LevelRule(
        ref,
        level,
        line,
        str(text).strip() if text is not None else None,
        str(pattern) if pattern is not None else None,
    )


def _correction(name: str, index: int, rule: dict) -> Correction:
    """One rule that corrects what the OCR read wrong, checked before it is used.

    Args:
        name: The name of the file the rule is written for.
        index: The position of the rule in its list, the one the error names.
        rule: The rule as it is written in the file.

    Returns:
        Correction: The rule, with the line, the text to replace and what replaces it.

    Raises:
        ValueError: When the reference is missing or does not cite the original, when the rule has
            no line, no text to replace or no text to put in its place, when one of the two texts
            has a line break in it, and when the count is not a whole number of at least one.
    """
    _known(name, rule, CORRECTION_KEYS, index)
    ref = _ref(name, index, rule)
    if not ref.startswith(CORRECTION_REFS):
        raise ValueError(
            f"{name}: correction rule {index} has a ref that does not cite the original"
        )
    line, before, after = rule.get("line"), rule.get("before"), rule.get("after")
    if line is None or before is None or after is None:
        raise ValueError(f"{name}: correction rule {index} has no line, no before or no after")
    if "\n" in str(before) or "\n" in str(after):
        raise ValueError(f"{name}: correction rule {index} has a text with a line break in it")
    count = rule.get("count", MIN_COUNT)
    if not isinstance(count, int) or count < MIN_COUNT:
        raise ValueError(
            f"{name}: correction rule {index} has a count that is not a whole number of at least 1"
        )
    return Correction(ref, int(line), str(before), str(after), int(count))


def _title(name: str, title: dict | None) -> Title | None:
    """The title of the act of one document, checked before it is used.

    Args:
        name: The name of the file the rule is written for, the one the error names.
        title: What the entry of the document says about the title, None when it says nothing.

    Returns:
        Title | None: The title, or None when the document keeps the one it has.

    Raises:
        ValueError: When the reference is missing, when the title has both an addressing and when it
            has neither, and when the line it names has no text to check the line against.
    """
    if title is None:
        return None
    _known(name, title, TITLE_KEYS)
    ref = _ref(name, None, title)
    line, text, add = title.get("line"), title.get("text"), title.get("add")
    if line is not None and add is not None:
        raise ValueError(f"{name}: title has both a line and a text to add")
    if line is None and add is None:
        raise ValueError(f"{name}: title has neither a line nor a text to add")
    if line is not None and not str(text or "").strip():
        raise ValueError(f"{name}: title has a line with no text to check")
    return Title(
        ref,
        line,
        str(text).strip() if text is not None else None,
        str(add).strip() if add is not None else None,
    )


def _rewrite(name: str, index: int, rule: dict, folder: Path) -> Rewrite:
    """One block a person wrote back as Markdown, read from the file its rule names.

    Args:
        name: The name of the file the rules are written for, the one the error names.
        index: The position of the rule in its list, the one the error names.
        rule: The rule as it is written in the file, with the lines of the block and the name of
            the file the block is written in.
        folder: The `rewrites` folder that stands next to the file of the rules.

    Returns:
        Rewrite: The rule, with the text of its file and the differences it lists.

    Raises:
        ValueError: When the reference is missing, when the file is missing, is not a name or is not
            there, when the block has no lines of its own, when a difference has no reference, does
            not cite the original or has a text that is not a text, and when the rule or one of its
            differences has a key this does not know.
    """
    _known(name, rule, REWRITE_KEYS, index)
    ref = _ref(name, index, rule)
    text = _written_text(name, index, rule, folder)
    start, end = _line(name, index, rule, "start"), _line(name, index, rule, "end")
    if start > end:
        raise ValueError(f"{name}: rewrite rule {index} has a start after its end")
    return Rewrite(
        ref,
        start,
        end,
        text,
        tuple(_difference(name, index, it) for it in rule.get("differences") or ()),
    )


def _written_text(name: str, index: int, rule: dict, folder: Path) -> str:
    """The block written back by hand, read from the file of the `rewrites` folder its rule names.

    Args:
        name: The name of the file the rules are written for, the one the error names.
        index: The position of the rule in its list, the one the error names.
        rule: The rule as it is written in the file, with the name of its file.
        folder: The `rewrites` folder that stands next to the file of the rules.

    Returns:
        str: What the file says, read as it is written.

    Raises:
        ValueError: When the rule has no file, when what it writes is not a name of a file of that
            folder, and when that file is not there.
    """
    written = str(rule.get("file") or "").strip()
    if not written:
        raise ValueError(f"{name}: rewrite rule {index} has no file")
    if "/" in written or "\\" in written or ".." in written:
        raise ValueError(f"{name}: rewrite rule {index} has a file that is not a name")
    path = folder / written
    if not path.is_file():
        raise ValueError(f"{name}: rewrite rule {index} has a file that is not in the folder")
    return path.read_text(encoding="utf-8")


def _line(name: str, index: int, rule: dict, key: str) -> int:
    """The first or the last line of the block a rewrite was written on, as the file writes it.

    Args:
        name: The name of the file the rules are written for, the one the error names.
        index: The position of the rule in its list, the one the error names.
        rule: The rule as it is written in the file.
        key: The key the line is written under, `start` or `end`.

    Returns:
        int: The line, a whole number of at least one.

    Raises:
        ValueError: When the rule has no line under that key or the number is not a whole one of at
            least one.
    """
    value = rule.get(key)
    if not isinstance(value, int) or value < MIN_LINE:
        raise ValueError(
            f"{name}: rewrite rule {index} has a {key} that is not a whole number of at least 1"
        )
    return int(value)


def _difference(name: str, index: int, difference: dict) -> Difference:
    """One difference a rewrite lists between the words of its block and those of the original.

    Args:
        name: The name of the file the rules are written for, the one the error names.
        index: The position of the rule the difference is written under, the one the error names.
        difference: The difference as it is written in the file.

    Returns:
        Difference: The difference, with the words it says and the place it was checked on.

    Raises:
        ValueError: When the reference is missing or does not cite the original, when one of the two
            texts is not a text, and when the difference has a key this does not know.
    """
    _known(name, difference, DIFFERENCE_KEYS, index)
    ref = _ref(name, index, difference)
    if not ref.startswith(DIFFERENCE_REFS):
        raise ValueError(
            f"{name}: rewrite rule {index} has a difference ref that does not cite the original"
        )
    before, after = difference.get("before", ""), difference.get("after", "")
    if not isinstance(before, str) or not isinstance(after, str):
        raise ValueError(f"{name}: rewrite rule {index} has a difference text that is not one")
    return Difference(ref, before, after)


def _ref(name: str, index: int | None, rule: dict) -> str:
    """The reference a rule cannot do without, the one the report writes next to it.

    Args:
        name: The name of the file the rule is written for.
        index: The position of the rule in its list, None for the title of the document.
        rule: The rule as it is written in the file.

    Returns:
        str: The reference, stripped.

    Raises:
        ValueError: When the rule has no reference.
    """
    ref = str(rule.get("ref") or "").strip()
    if not ref:
        where = f"rule {index}" if index is not None else "title"
        raise ValueError(f"{name}: {where} has no ref")
    return ref


def _compiles(name: str, where: str, pattern: str) -> None:
    """Raise when a pattern written in the file of the rules does not compile.

    Args:
        name: The name of the file the rule is written in.
        where: Which rule the pattern was written on, the one the error names.
        pattern: The pattern as it is written.

    Raises:
        ValueError: When the pattern is not a regular expression.
    """
    try:
        re.compile(pattern)
    except re.error as error:
        raise ValueError(f"{name}: {where} has a pattern that does not compile") from error


def _exclude(name: str, entry: dict) -> str | None:
    """The reason the document is left out of the knowledge base, read from its entry.

    Args:
        name: The name of the file the rules are written for, the one the error names.
        entry: The entry of the document.

    Returns:
        str | None: The reason, stripped, or None when the entry says nothing about it.

    Raises:
        ValueError: When the entry has an exclusion that is not a non-empty text.
    """
    if "exclude" not in entry:
        return None
    reason = entry["exclude"]
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError(f"{name}: entry has an exclude that is not a non-empty text")
    return reason.strip()


def _rule(kind: str, name: str, index: int, rule: dict) -> Rule:
    """One rule of a document, checked before it is used.

    Args:
        kind: `keep` or `drop`.
        name: The name of the file the rule is written for.
        index: The position of the rule in its list, the one the error names.
        rule: The rule as it is written in the file.

    Returns:
        Rule: The rule, with its selector filled in.

    Raises:
        ValueError: When the reference is missing, when both selectors are there or neither is, and
            when the rule or its range has a key this does not know.
    """
    _known(name, rule, RULE_KEYS, index)
    ref = str(rule.get("ref") or "").strip()
    if not ref:
        raise ValueError(f"{name}: rule {index} has no ref")
    heading = rule.get("heading")
    span = rule.get("range")
    if heading is not None and span is not None:
        raise ValueError(f"{name}: rule {index} has both a heading and a range")
    if heading is None and span is None:
        raise ValueError(f"{name}: rule {index} has neither a heading nor a range")
    if span is not None:
        _known(name, span, RANGE_KEYS, index, "range.")
        if not str(span.get("from") or "").strip():
            raise ValueError(f"{name}: rule {index} has a range with no from anchor")
    return Rule(
        kind=kind,  # type: ignore[arg-type]
        ref=ref,
        heading=_path(heading),
        range_from=str(span["from"]).strip() if span and span.get("from") else None,
        range_to=str(span["to"]).strip() if span and span.get("to") else None,
        within=_path(rule.get("within")),
    )


def _known(
    name: str, entry: dict, keys: frozenset[str], index: int | None = None, prefix: str = ""
) -> None:
    """Raise when an entry of the rules file has a key this does not know.

    Args:
        name: The name of the file the entry is written in.
        entry: The entry read from the file.
        keys: The keys it may have.
        index: The position of the rule in its list, when the entry is a rule.
        prefix: What to write in front of the unknown key in the message.

    Raises:
        ValueError: When a key is not one of `keys`.
    """
    for key in sorted(set(entry) - keys):
        where = f"rule {index}" if index is not None else "entry"
        raise ValueError(f"{name}: {where} has the unknown key {prefix}{key}")


def _path(prefix: object) -> tuple[str, ...] | None:
    """The heading path written in the file, as a tuple of texts.

    Args:
        prefix: The path as it is written, a list of texts or nothing.

    Returns:
        tuple[str, ...] | None: The texts stripped, or None when there is no path.
    """
    if prefix is None:
        return None
    if isinstance(prefix, list):
        return tuple(str(text).strip() for text in prefix)
    return (str(prefix).strip(),)


def apply_scope(text: str, scope: DocumentScope | None) -> ScopeResult:
    """Keep the parts of `text` the rules `scope` select, and report what is left.

    Args:
        text: The whole text of the document, front matter included.
        scope: The rules written for the document, or None when it has none.

    Returns:
        ScopeResult: The text with the parts that stay and the report of what was kept, what was
            dropped and which rules matched nothing. A document with no rule is given back exactly
            as it was, as one part.
    """
    lines = _split_lines(text)
    scope = scope or DocumentScope(keep=(), drop=(), noise=Noise())
    front, blocks = _blocks(text, lines)
    decisions = _decisions(blocks, scope)
    kept = _parts(lines, blocks, decisions, True)
    dropped = _parts(lines, blocks, decisions, False)
    return ScopeResult(
        text=text if not dropped else _text(lines, front, blocks, decisions),
        kept=kept,
        dropped=dropped,
        unmatched_rules=[rule for rule in (*scope.keep, *scope.drop) if not _matches(blocks, rule)],
        whole=not dropped,
    )


def _decisions(blocks: list[_Block], scope: DocumentScope) -> dict[int, tuple[bool, str]]:
    """What every block does: stay or go, with the reason it does.

    What a keep rule selects stays, what a drop rule selects does not and a drop rule wins, and the
    noise goes too. The headings above what stays come back, unless a rule took them away.

    Args:
        blocks: The top-level blocks of the document, in the order they are written.
        scope: The rules of the document.

    Returns:
        dict[int, tuple[bool, str]]: True and the reason for the blocks that stay, False and the
            reason for the ones that go, by position in the block list.
    """
    kept: dict[int, str] = {}
    dropped: dict[int, str] = {}
    for rule in scope.keep:
        for index in _matches(blocks, rule):
            kept.setdefault(index, rule.ref)
    if not scope.keep:
        kept = {index: WHOLE for index in range(len(blocks))}
    for rule in scope.drop:
        for index in _matches(blocks, rule):
            kept.pop(index, None)
            dropped[index] = rule.ref
    for index, code in _noise(blocks, scope.noise).items():
        kept.pop(index, None)
        dropped[index] = code
    for index in sorted(kept):
        for ancestor in blocks[index].ancestors:
            if ancestor not in dropped:
                kept.setdefault(ancestor, ANCESTOR)
    for index in range(len(blocks)):
        if index not in kept and index not in dropped:
            dropped[index] = NOT_SELECTED
    return {index: (True, reason) for index, reason in sorted(kept.items())} | {
        index: (False, reason) for index, reason in sorted(dropped.items())
    }


def _parts(
    lines: list[str], blocks: list[_Block], decisions: dict[int, tuple[bool, str]], kept: bool
) -> list[Part]:
    """The parts that stay or the parts that go, one for every run of blocks that go together.

    Args:
        lines: The lines of the document, endings included.
        blocks: The top-level blocks of the document, in the order they are written.
        decisions: What every block does, as `_decisions` returns it.
        kept: Whether the parts of the blocks that stay are the ones looked for.

    Returns:
        list[Part]: The parts, in the order they are written, each one named after the heading path
            of its first block and with the reason of its first block.
    """
    parts: list[Part] = []
    previous: int | None = None
    for index, block in enumerate(blocks):
        if decisions[index][0] is not kept:
            continue
        if (
            previous is not None
            and parts
            and parts[-1].reason == decisions[index][1]
            and _together(lines, previous, index, blocks)
        ):
            parts[-1] = Part(
                parts[-1].heading_path, parts[-1].start_line, block.end, parts[-1].reason
            )
        else:
            parts.append(Part(block.path, block.start, block.end, decisions[index][1]))
        previous = index
    return parts


def _together(lines: list[str], previous: int, index: int, blocks: list[_Block]) -> bool:
    """Whether the block at `index` goes together with the block before it.

    Two blocks go together when nothing but blank lines is written between them.

    Args:
        lines: The lines of the document, endings included.
        previous: The position of the block before it.
        index: The position of the block.
        blocks: The top-level blocks of the document, in the order they are written.

    Returns:
        bool: True when only blank lines separate the two blocks.
    """
    before = blocks[previous]
    return not "".join(lines[before.end : blocks[index].start - 1]).strip()


def _text(
    lines: list[str],
    front: tuple[int, int] | None,
    blocks: list[_Block],
    decisions: dict[int, tuple[bool, str]],
) -> str:
    """The lines that stay, written as they are written in the document.

    The front matter is always written first. What is written between two parts that stay stays as
    it is when it is blank lines only; where something was taken away, one blank line goes in.

    Args:
        lines: The lines of the document, endings included.
        front: The lines of the front matter, both included, or None.
        blocks: The top-level blocks of the document, in the order they are written.
        decisions: What every block does, as `_decisions` returns it.

    Returns:
        str: The text with the parts that stay.
    """
    ending = _ending(lines)
    runs = [(block.start, block.end) for index, block in enumerate(blocks) if decisions[index][0]]
    runs = ([(front[0], front[1])] if front else []) + runs
    out: list[str] = []
    previous = 0
    for index, (start, end) in enumerate(runs):
        if index:
            gap = "".join(lines[previous : start - 1])
            out.append(gap if not gap.strip() else ending)
        out.append("".join(lines[start - 1 : end]))
        previous = end
    return "".join(out)


def _matches(blocks: list[_Block], rule: Rule) -> set[int]:
    """The blocks `rule` selects.

    A heading rule matches a block whose path has at least as many elements and whose elements start
    with the ones of the prefix. A range rule matches the blocks from the one the `from` anchor is
    written in up to the one the `to` anchor is written in, that one not included, and nothing more
    than what `within` leaves in sight.

    Args:
        blocks: The top-level blocks of the document, in the order they are written.
        rule: The rule.

    Returns:
        set[int]: The positions of the blocks the rule selects, empty when it selects none.
    """
    if rule.heading is not None:
        return {
            index for index, block in enumerate(blocks) if _matches_path(block.path, rule.heading)
        }
    inside = [index for index, block in enumerate(blocks) if _in_sight(block, rule.within)]
    start = next((index for index in inside if _anchor(blocks[index], rule.range_from)), None)
    if start is None:
        return set()
    first = inside.index(start)
    stop = len(inside)
    if rule.range_to:
        stop = next(
            (
                position
                for position in range(first + 1, len(inside))
                if _anchor(blocks[inside[position]], rule.range_to)
            ),
            stop,
        )
    return set(inside[first:stop])


def _in_sight(block: _Block, within: tuple[str, ...] | None) -> bool:
    """Whether `block` is in sight of a range rule limited by the path `within`.

    Args:
        block: The block.
        within: The heading path the search is limited to, None when it is not limited.

    Returns:
        bool: True when the block is in sight of the rule.
    """
    return within is None or _matches_path(block.path, within)


def _matches_path(path: tuple[str, ...], prefix: tuple[str, ...]) -> bool:
    """Whether the path `path` is one the prefix `prefix` selects.

    Args:
        path: The path of a block.
        prefix: The path the rule was written with.

    Returns:
        bool: True when the path has at least as many elements and each of them starts with the text
            the rule writes at its place.
    """
    return len(path) >= len(prefix) and all(
        _normal(path[index]).startswith(_normal(text)) for index, text in enumerate(prefix)
    )


def _anchor(block: _Block, anchor: str | None) -> bool:
    """Whether the text of `block` is the text the anchor `anchor` quotes.

    Args:
        block: The block the anchor is looked for in.
        anchor: The text of the anchor.

    Returns:
        bool: True when the block holds that text.
    """
    return bool(anchor) and _normal(anchor) in _normal(block.text)


def _noise(blocks: list[_Block], noise: Noise) -> dict[int, str]:
    """The blocks that are noise, with the code of the rule that takes them away.

    Args:
        blocks: The top-level blocks of the document, in the order they are written.
        noise: The noise the document drops.

    Returns:
        dict[int, str]: The position of every block that is noise and the code of the rule of it.
    """
    found: dict[int, str] = {}
    if noise.drop_toc:
        for index, block in enumerate(blocks):
            if block.kind == "heading" and _bare(block.heading) in TOC_HEADINGS:
                found.update(dict.fromkeys(_section(blocks, index), TOC))
            elif block.kind in ("paragraph", "table") and _mostly_dot_leaders(block.text):
                found[index] = TOC
    if noise.min_repeats is not None:
        found.update(_repeated_lines(blocks, noise.min_repeats))
    if noise.drop_front_page:
        first = next(
            (index for index, block in enumerate(blocks) if block.kind == "heading"), len(blocks)
        )
        found.update(dict.fromkeys(range(first), FRONT_PAGE))
    return found


def _repeated_lines(blocks: list[_Block], min_repeats: int) -> dict[int, str]:
    """The paragraphs of a single line written the same way at least `min_repeats` times.

    Args:
        blocks: The top-level blocks of the document, in the order they are written.
        min_repeats: How many times the line has to be written to be a page header or a footer.

    Returns:
        dict[int, str]: The position of every occurrence and the code of the rule.
    """
    seen: dict[str, list[int]] = {}
    for index, block in enumerate(blocks):
        if block.kind == "paragraph" and len(block.text.splitlines()) == 1:
            seen.setdefault(_normal(block.text), []).append(index)
    return {
        index: REPEATED_LINE
        for lines in seen.values()
        if len(lines) >= min_repeats
        for index in lines
    }


def _section(blocks: list[_Block], index: int) -> list[int]:
    """The heading at `index` and every block that sits under it.

    Args:
        blocks: The top-level blocks of the document, in the order they are written.
        index: The position of the heading in the list.

    Returns:
        list[int]: The position of the heading and of the blocks under it, up to the next heading of
            the same level or of a higher one.
    """
    section = [index]
    for following in range(index + 1, len(blocks)):
        if blocks[following].level and blocks[following].level <= blocks[index].level:
            return section
        section.append(following)
    return section


def _mostly_dot_leaders(text: str) -> bool:
    """Whether more than half of the lines of `text` are rows of dots and a page number.

    Args:
        text: The source lines of the block.

    Returns:
        bool: True when more than half of its lines end with a row of dots and a number.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    return bool(lines) and sum(1 for line in lines if DOT_LEADER.search(line)) * 2 > len(lines)


def _bare(text: str) -> str:
    """The text of a heading as the rule looks for it: casefolded and without what comes after.

    Args:
        text: The text of the heading.

    Returns:
        str: The text, casefolded and stripped of the punctuation that follows the word.
    """
    return TRAILING_PUNCTUATION.sub("", _normal(text))


def _blocks(text: str, lines: list[str]) -> tuple[tuple[int, int] | None, list[_Block]]:
    """The front matter of the document and its top-level blocks, with their headings above.

    Args:
        text: The whole text of the document.
        lines: The lines of the document, endings included.

    Returns:
        tuple: The lines of the front matter, both included, or None when there is none, and the
            blocks in the order they are written.
    """
    blocks: list[_Block] = []
    stack: list[int] = []
    front: tuple[int, int] | None = None
    for start, end, kind, level, text_of_block, heading in _top_level(text, lines):
        if kind == "front_matter":
            front = (start, end)
            continue
        while stack and kind == "heading" and blocks[stack[-1]].level >= level:
            stack.pop()
        path = tuple(blocks[index].heading for index in stack)
        if kind == "heading":
            path = (*path, heading)
        blocks.append(_Block(kind, level, start, end, text_of_block, path, tuple(stack), heading))
        if kind == "heading":
            stack.append(len(blocks) - 1)
    return front, blocks


def _top_level(text: str, lines: list[str]) -> Iterator[tuple[int, int, str, int, str, str]]:
    """Yield the top-level blocks the parser sees, the front matter included.

    Args:
        text: The whole text of the document.
        lines: The lines of the document, endings included.

    Yields:
        tuple: The 1-based first line, the 1-based last line, the kind the parser read, the level
            of a heading (0 for every other block), the text of the block as it is written and the
            text of the heading, empty for every other block.
    """
    tokens = _parser().parse(text)
    for index, token in enumerate(tokens):
        if token.level != 0 or token.map is None:
            continue
        following = tokens[index + 1] if index + 1 < len(tokens) else None
        heading = ""
        if token.type == "heading_open" and following is not None and following.type == "inline":
            heading = following.content.strip()
        yield (
            token.map[0] + 1,
            token.map[1],
            token.type[: -len("_open")] if token.type.endswith("_open") else token.type,
            _level(token),
            _text_of(token, lines),
            heading,
        )


def _level(token) -> int:
    """The level of a heading token, 0 for every other block.

    Args:
        token: The token the parser read.

    Returns:
        int: The number the heading tag is made of, 0 when the block is not a heading.
    """
    return int(token.tag[1:]) if token.tag.startswith("h") and token.tag[1:].isdigit() else 0


def _text_of(token, lines: list[str]) -> str:
    """The source lines of a block, endings included.

    Args:
        token: The token the parser read, the one that opens the block.
        lines: The lines of the document, endings included.

    Returns:
        str: The lines of the block, written as they are written in the document.
    """
    return "".join(lines[token.map[0] : token.map[1]])


def _split_lines(text: str) -> list[str]:
    """Split `text` into lines with their endings, the way the parser counts them.

    Args:
        text: The whole text of the document.

    Returns:
        list[str]: The lines, each one with the ending it has in the text.
    """
    lines: list[str] = []
    position = 0
    for match in LINE_END.finditer(text):
        lines.append(text[position : match.end()])
        position = match.end()
    if position < len(text):
        lines.append(text[position:])
    return lines


def _ending(lines: list[str]) -> str:
    """The ending the lines of the document end with.

    Args:
        lines: The lines of the document, endings included.

    Returns:
        str: The first ending found, a line feed when no line has one.
    """
    for line in lines:
        match = LINE_END.search(line)
        if match is not None:
            return match.group()
    return "\n"


def _normal(text: str) -> str:
    """`text` with the whitespace collapsed and the letters casefolded, the way texts are compared.

    Args:
        text: The text.

    Returns:
        str: The text as it is compared.
    """
    return WHITESPACE.sub(" ", text).strip().casefold()

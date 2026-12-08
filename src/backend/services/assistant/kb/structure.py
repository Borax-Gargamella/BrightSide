r"""The heading tree and the OCR corrections the documents are given before the index is built.

The text of a document is never rewritten: four things only change, each one by a rule written for
the document with the reference it comes from. The level of a line, when a heading has to become a
paragraph or a paragraph has to become a heading of another level; the title of the act, when a line
of the document has to become the level 1 heading or when the document has none and it has to be
added; the word or the number the OCR read wrong, corrected as many times as its rule counts it,
wherever the original shows it; and a block of lines a person wrote back by hand as Markdown, which
is the one thing that puts new lines in the document.

A block is written back only when its words are the words of the text written for it but for the
differences the rule lists one by one, every one of them used at least once. The tags, the markers
a line opens with, the `*`, the `|` and the `$` and the rows that are only the separator of the
columns of a table are not words, and what is left is split on the whitespace; a line that opens
with a number and a dot is text and stays. The words of the block are the ones the corrections
made, and a rewrite that overlaps one another rewrite does nothing.

The lines are addressed by the number they have in the document as it was given, which is frozen,
with the text they are expected to have as a guard: a rule whose guard does not match reports
itself and changes nothing, and so does one that matches a line it has nothing to change on, as a
rule written on a line a rewrite took does. The corrections are applied first, then the rewrites,
then the level rules in the order they are written, the last one that matches a line being the one
that does it, and last of all the title, so that the lines the other rules are written on keep the
number they have in the document as it was given and move only by the lines a rewrite put in. What
changed is reported line by line with the reference of the rule that did it, and so is every rule
that matched nothing. The line endings are the ones the document came with and the lines nothing
changed are byte for byte the same.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from html import unescape

from markdown_it.token import Token

from services.assistant.kb.normalization import _ATX_MARKER, _split_ending, _split_lines
from services.assistant.kb.validation import _parser

LEVEL = "LEVEL"
"""The kind of a change that gives a line the level its rule says."""

CORRECTION = "CORRECTION"
"""The kind of a change that fixes what the OCR read wrong."""

TITLE = "TITLE"
"""The kind of a change that puts the title of the act where it belongs."""

TITLE_LEVEL = 1
"""The level an added title is written at."""

TITLE_LINES = 2
"""The lines an added title puts in the document: the heading and the blank line that follows it."""

REWRITE = "REWRITE"
"""The kind of a change that writes a block of the document back as the Markdown written for it."""

HEADING = "heading"
"""What the rules call a line the parser reads as a heading of its own."""

PARAGRAPH = "paragraph"
"""What the rules call a line the parser reads as a paragraph all by itself."""

ADDRESSABLE = {f"{HEADING}_open": HEADING, f"{PARAGRAPH}_open": PARAGRAPH}
"""The blocks the rules can reach, and the name every line of one of them is known by."""

WHITESPACE = re.compile(r"\s+")
"""The whitespace collapsed before two texts are compared."""

LINE_END = re.compile(r"\r\n|\r|\n")
"""The endings that end a line, the same the parser counts."""

HTML_TAG = re.compile(r"<[^>]+>")
"""An HTML tag, which is not a word of the text a rewrite is checked on."""

MARKER = re.compile(r"^(?:#{1,6} |[-*>] )", re.MULTILINE)
"""The marker a line of Markdown opens with: the hashes of a heading, the dash, the star or the
quote. A line that opens with a number and a dot is text and the marker leaves it alone."""

MARK = re.compile(r"[*|$]")
"""The characters of Markdown that are not words, wherever they are written."""

SEPARATOR_ROW = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*$")
"""A line that is only the separator of the columns of a table, which is no word either."""


@dataclass(frozen=True)
class Difference:
    """One run of words a rewrite is allowed to have written differently from the original.

    Args:
        ref: The place of the original the difference was checked on, never empty.
        before: The words of the original the rewrite writes otherwise, one space between them,
            empty when the rewrite only adds words.
        after: The words the rewrite writes, one space between them, empty when the original had
            words the rewrite does not have.
    """

    ref: str
    before: str = ""
    after: str = ""


@dataclass(frozen=True)
class Rewrite:
    """A block of the document a person wrote back as Markdown, with the differences it allows.

    Args:
        ref: The reference the block was written from, never empty.
        start: The 1-based line the block starts on, in the numbering of the document as it was
            given.
        end: The 1-based line the block ends on, included.
        text: The Markdown written by hand, any number of lines, with the line endings the document
            has when it goes back in.
        differences: The runs of words the rewrite may have differently from the block, every one of
            them used at least once.
    """

    ref: str
    start: int
    end: int
    text: str
    differences: tuple[Difference, ...] = ()


@dataclass(frozen=True)
class LevelRule:
    """One line of the document whose level has to change, and the reference the rule comes from.

    Args:
        ref: The text quoted from the reference sources document, never empty.
        level: The level the line becomes, 0 when it has to become a paragraph.
        line: The 1-based number of the line in the document as it was given, None when the rule is
            written with a pattern instead.
        text: The text the line is expected to have, compared collapsed and casefolded.
        match: The pattern the lines are matched against, compiled as it is written.
    """

    ref: str
    level: int
    line: int | None
    text: str | None
    match: str | None


@dataclass(frozen=True)
class Correction:
    """One text the OCR read wrong, the line it sits on and the place that proves it.

    Args:
        ref: The place of the original the correction comes from, never empty.
        line: The 1-based number of the line in the document as it was given.
        before: The text to replace, which has to be written on that line exactly `count` times.
        after: What replaces it.
        count: How many times `before` has to be written on the line for the rule to do anything;
            every one of those occurrences is replaced.
    """

    ref: str
    line: int
    before: str
    after: str
    count: int = 1


@dataclass(frozen=True)
class Title:
    """The title of the act: a line of the document made level 1, or one that is added.

    Args:
        ref: The text quoted from the reference sources document, never empty.
        line: The 1-based number of the line that becomes the title, None when it is added.
        text: The text the line is expected to have, compared collapsed and casefolded.
        add: The title to add, written right after the front matter or at the top when there is no
            one.
    """

    ref: str
    line: int | None
    text: str | None
    add: str | None


@dataclass(frozen=True)
class Structure:
    """The rules written for one document.

    Args:
        levels: The rules that change the level of a line, in the order they are written.
        corrections: The rules that fix what the OCR read wrong, in the order they are written.
        title: The title of the act, None when the document keeps the one it has.
        rewrites: The blocks a person wrote back as Markdown, in the order they are written.
    """

    levels: tuple[LevelRule, ...]
    corrections: tuple[Correction, ...]
    title: Title | None
    rewrites: tuple[Rewrite, ...] = ()


EMPTY = Structure((), (), None)
"""The structure of a document no rule was written for."""


@dataclass(frozen=True)
class StructureChange:
    """One line the rules changed, with the reference of the rule that did it.

    Args:
        kind: One of `LEVEL`, `CORRECTION`, `REWRITE` and `TITLE`.
        line: The 1-based number the line has in the document as it was given, and for a title that
            was added the line it was put on in the text that comes out.
        before: The whole line as it was written, without its ending, empty for a line that was
            added.
        after: The whole line as it comes out, without its ending.
        ref: The reference the rule comes from.
    """

    kind: str
    line: int
    before: str
    after: str
    ref: str


@dataclass
class StructureResult:
    """What the rules written for one document did to it.

    Args:
        text: The text with the changes, the lines nothing changed byte for byte the same and the
            line endings the ones the document came with.
        changes: What changed, in the order the lines are written.
        unmatched: The rules that matched nothing, the corrections first, then the rewrites, then
            the levels and last the title.
    """

    text: str
    changes: list[StructureChange]
    unmatched: list[LevelRule | Correction | Title | Rewrite]


def apply_structure(text: str, structure: Structure | None) -> StructureResult:
    """Do what the rules `structure` say on the text `text`, and report what was done.

    The corrections go first, on the lines of the document as it was given; the rewrites go next, on
    the lines the corrections made, and the level rules and the title go last, on the lines the
    rewrites left.

    Args:
        text: The whole text of the document, front matter included, as it was given to the rules.
        structure: The rules written for the document, or None when it has none.

    Returns:
        StructureResult: The text with the changes, what changed and which rules matched nothing. A
            document with no rule comes back exactly as it was, with nothing to report.
    """
    structure = structure or EMPTY
    tokens = _parser().parse(text)
    pairs = [_split_ending(line) for line in _split_lines(text)]
    original = [body for body, _ in pairs]
    endings = _endings(pairs)
    bodies = list(original)
    reachable = _reachable(tokens)
    changes: list[StructureChange] = []
    unmatched: list[LevelRule | Correction | Title | Rewrite] = []

    for rule in structure.corrections:
        _correction(rule, original, bodies, changes, unmatched)
    blocks = _rewrites(structure.rewrites, original, bodies, endings, changes, unmatched)
    reachable = {line: role for line, role in reachable.items() if _moved(line, blocks) is not None}
    _levels(structure.levels, original, bodies, reachable, blocks, changes, unmatched)
    added = _title(structure.title, original, bodies, reachable, blocks, tokens, changes, unmatched)

    changes.sort(key=lambda change: change.line)
    return StructureResult(_text(bodies, endings, added, structure.title), changes, unmatched)


def _correction(
    rule: Correction,
    original: list[str],
    bodies: list[str],
    changes: list[StructureChange],
    unmatched: list[LevelRule | Correction | Title | Rewrite],
) -> None:
    """Replace on the line the rule names the text it says, every time it is written there.

    Args:
        rule: The rule, with the line it was written on, the text it looks for and how many times
            it has to be there.
        original: The lines of the document as they were given, without their endings.
        bodies: The lines as the rules have made them so far, without their endings.
        changes: The changes made so far, in the order the lines are written.
        unmatched: The rules that matched nothing, which the rule joins when it did.
    """
    index = rule.line - 1
    if index < 0 or index >= len(original) or original[index].count(rule.before) != rule.count:
        unmatched.append(rule)
        return
    before = bodies[index]
    bodies[index] = before.replace(rule.before, rule.after)
    if bodies[index] != before:
        changes.append(StructureChange(CORRECTION, rule.line, before, bodies[index], rule.ref))


def _levels(
    rules: tuple[LevelRule, ...],
    original: list[str],
    bodies: list[str],
    reachable: dict[int, str],
    blocks: list[tuple[int, int, int]],
    changes: list[StructureChange],
    unmatched: list[LevelRule | Correction | Title | Rewrite],
) -> None:
    """Give every line the rules reach the level they say, the last rule that matches winning.

    Args:
        rules: The rules, in the order they are written.
        original: The lines of the document as they were given, without their endings.
        bodies: The lines as the rules have made them so far, without their endings.
        reachable: The lines the rules can reach, by 0-based line of the document as it was given,
        with what the parser reads them as; the lines a rewrite wrote over are not there.
        blocks: The blocks a rewrite wrote over, as `_rewrites` returns them.
        changes: The changes made so far, in the order the lines are written.
        unmatched: The rules that matched nothing, in the order they are written.
    """
    winners: dict[int, LevelRule] = {}
    for rule in rules:
        found = _matched(original, reachable, rule.line, rule.text, rule.match)
        if not found:
            unmatched.append(rule)
        for index in found:
            winners[index] = rule
    for index, rule in sorted(winners.items()):
        where = _moved(index, blocks)
        before = bodies[where]
        bodies[where] = _leveled(before, reachable[index], rule.level)
        if bodies[where] != before:
            changes.append(StructureChange(LEVEL, index + 1, before, bodies[where], rule.ref))


def _title(
    title: Title | None,
    original: list[str],
    bodies: list[str],
    reachable: dict[int, str],
    blocks: list[tuple[int, int, int]],
    tokens: list[Token],
    changes: list[StructureChange],
    unmatched: list[LevelRule | Correction | Title | Rewrite],
) -> int | None:
    """Make the line the title says a heading of the first level, or add the title it gives.

    Args:
        title: The title of the act, None when the document has none written for it.
        original: The lines of the document as they were given, without their endings.
        bodies: The lines as the rules have made them so far, without their endings.
        reachable: The lines the rules can reach, by 0-based line of the document as it was given,
        with what the parser reads them as; the lines a rewrite wrote over are not there.
        blocks: The blocks a rewrite wrote over, as `_rewrites` returns them.
        tokens: The tokens the parser read from the document.
        changes: The changes made so far, in the order the lines are written.
        unmatched: The rules that matched nothing, the title being the last of them.

    Returns:
        int | None: How many lines of the text as the rules made it come before an added title,
            None when nothing is added.
    """
    if title is None:
        return None
    if title.add is not None:
        added = _shift(_insertion_point(tokens), blocks)
        changes.append(
            StructureChange(TITLE, added + 1, "", f"{'#' * TITLE_LEVEL} {title.add}", title.ref)
        )
        return added
    found = _matched(original, reachable, title.line, title.text, None)
    if not found:
        unmatched.append(title)
        return None
    where = _moved(found[0], blocks)
    before = bodies[where]
    bodies[where] = _leveled(before, reachable[found[0]], TITLE_LEVEL)
    if bodies[where] != before:
        changes.append(StructureChange(TITLE, found[0] + 1, before, bodies[where], title.ref))
    return None


def _matched(
    original: list[str],
    reachable: dict[int, str],
    line: int | None,
    text: str | None,
    pattern: str | None,
) -> list[int]:
    """The lines a rule reaches, by 0-based line, none when its guard does not match.

    Args:
        original: The lines of the document as they were given, without their endings.
        reachable: The lines the rules can reach, by 0-based line, with what the parser reads them
            as.
        line: The 1-based number of the line the rule was written on, None when it has a pattern.
        text: The text the guard expects on that line, compared collapsed and casefolded.
        pattern: The pattern the lines are matched against, compiled as it is written.

    Returns:
        list[int]: The lines the rule does what it says on, empty when it matches nothing.
    """
    if line is not None:
        index = line - 1
        if index not in reachable:
            return []
        guarded = _normal(_text_of(original[index], reachable[index]))
        return [index] if guarded == _normal(text or "") else []
    return [
        index
        for index in sorted(reachable)
        if re.fullmatch(pattern or "", _collapsed(_text_of(original[index], reachable[index])))
    ]


def _leveled(line: str, role: str, level: int) -> str:
    """The line as it becomes when it has to be a heading of `level`, 0 when it is a paragraph.

    Args:
        line: The line as the rules made it so far, without its ending.
        role: What the parser reads the line as, `heading` or `paragraph`.
        level: The level the line has to become, 0 when the marker has to go away.

    Returns:
        str: The line with the marker it has to have, the one it has when that is the same.
    """
    match = _ATX_MARKER.match(line) if role == HEADING else None
    if match is None:
        return f"{'#' * level} {line}" if level else line
    text = match.group("text") or ""
    marker = "#" * level
    if not marker:
        return f"{match.group('indent')}{text}"
    return f"{match.group('indent')}{marker} {text}"


def _insertion_point(tokens: list[Token]) -> int:
    """How many lines of the document come before a title that has to be added.

    Args:
        tokens: The tokens the parser read from the document.

    Returns:
        int: The lines of the document that come first, none when there is no front matter.
    """
    for token in tokens:
        if token.type == "front_matter" and token.map is not None:
            return token.map[1]
    return 0


def _text(
    bodies: list[str],
    endings: list[str],
    added: int | None,
    title: Title | None,
) -> str:
    """Write the lines back with the endings they came with, with the title where it has to go.

    Args:
        bodies: The lines as the rules made them, without their endings.
        endings: The ending every one of those lines has, the lines a rewrite wrote having the one
            the document uses.
        added: How many of them come before an added title, None when nothing is added.
        title: The title that was added, None when nothing was added.

    Returns:
        str: The text of the document, with the line endings it came with.
    """
    lines = [body + ending for body, ending in zip(bodies, endings, strict=True)]
    if added is not None and title is not None:
        ending = _ending(endings)
        lines[added:added] = [f"{'#' * TITLE_LEVEL} {title.add}{ending}", ending]
    return "".join(lines)


def _endings(pairs: list[tuple[str, str]]) -> list[str]:
    """The ending every line of the document came with, as it came.

    Args:
        pairs: The lines of the document, each one with its ending.

    Returns:
        list[str]: The endings, in the order the lines are written.
    """
    return [ending for _, ending in pairs]


def _ending(endings: list[str]) -> str:
    """The ending the lines of the document end with.

    Args:
        endings: The endings the lines came with, the lines a rewrite wrote having the one the
            document uses.

    Returns:
        str: The first ending found, a line feed when no line has one.
    """
    for ending in endings:
        if ending:
            return ending
    return "\n"


def _reachable(tokens: list[Token]) -> dict[int, str]:
    """The lines the rules can reach: the headings and the paragraphs the parser reads on one line.

    The front matter, the code and the tables never give such a line, and neither does a heading
    written with the underline.

    Args:
        tokens: The tokens the parser read from the document.

    Returns:
        dict[int, str]: What the parser reads every line the rules can reach, by 0-based line.
    """
    return {
        token.map[0]: role
        for token in tokens
        if (role := ADDRESSABLE.get(token.type)) is not None
        and token.map is not None
        and token.map[1] - token.map[0] == 1
    }


def _text_of(line: str, role: str) -> str:
    """The text of a line the rules compare: what the marker leaves out of a heading.

    Args:
        line: The line, without its ending.
        role: What the parser reads the line as, `heading` or `paragraph`.

    Returns:
        str: The text of the line, with the marker taken off when it is written on it.
    """
    if role != HEADING:
        return line
    match = _ATX_MARKER.match(line)
    return (match.group("text") or "") if match is not None else line


def _collapsed(text: str) -> str:
    """`text` with the whitespace collapsed, the way a pattern is matched on it.

    Args:
        text: The text.

    Returns:
        str: The text with every run of whitespace brought to one space and the ends stripped.
    """
    return WHITESPACE.sub(" ", text).strip()


def _normal(text: str) -> str:
    """`text` with the whitespace collapsed and the letters casefolded, the way texts are compared.

    Args:
        text: The text.

    Returns:
        str: The text as it is compared.
    """
    return _collapsed(text).casefold()


def _lines(text: str) -> list[str]:
    """The lines a rewrite is written on, the ones its text is made of.

    Args:
        text: The Markdown written by hand, any number of lines.

    Returns:
        list[str]: The lines, without their endings, in the order they are written.
    """
    return text.splitlines()


def _rewrite_words(text: str) -> list[str]:
    """The words of a text, the words a rewrite is checked on being the words of its block.

    The HTML tags go, and so do the markers a line opens with, the characters `*`, the `|`, the `$`
    and the lines that are only the separator of the columns of a table; what is left is split on
    the whitespace, with the HTML entities brought back to what they stand for. A line that opens
    with a number and a dot is text and its marker stays a word.

    Args:
        text: The text, the lines of the block as the document has them or the ones written for it.

    Returns:
        list[str]: The words, in the order they are written.
    """
    text = HTML_TAG.sub(" ", text)
    text = "\n".join(line for line in text.splitlines() if not SEPARATOR_ROW.fullmatch(line))
    return unescape(MARK.sub("", MARKER.sub("", text))).split()


def _checks_out(rule: Rewrite, text: str) -> bool:
    """Whether the words of the block are the words written for it but for the ones the rule lists.

    Every run of words the two texts do not share has to be one of the differences the rule writes,
    and every difference the rule writes has to be used by at least one of them.

    Args:
        rule: The rule, with the differences it lists.
        text: The lines of the block, as the corrections made them.

    Returns:
        bool: True when the rule says every difference there is and says nothing that is not.
    """
    before, after = _rewrite_words(text), _rewrite_words(rule.text)
    left = list(rule.differences)
    for change, start, stop, other_start, other_stop in difflib.SequenceMatcher(
        None, before, after, autojunk=False
    ).get_opcodes():
        if change == "equal":
            continue
        words = (" ".join(before[start:stop]), " ".join(after[other_start:other_stop]))
        found = _finding(left, words)
        if found is None:
            return False
        left[found] = None
    return all(difference is None for difference in left)


def _finding(differences: list[Difference | None], words: tuple[str, str]) -> int | None:
    """The place of the first difference of the rule that has those words, None when none has them.

    Args:
        differences: The differences the rule writes, the ones already used being None.
        words: The words of the block and the words written for them, in the two texts.

    Returns:
        int | None: The place of the difference in the rule, None when no unused one has them.
    """
    for position, difference in enumerate(differences):
        if difference is not None and (difference.before, difference.after) == words:
            return position
    return None


def _rewrites(
    rules: tuple[Rewrite, ...],
    original: list[str],
    bodies: list[str],
    endings: list[str],
    changes: list[StructureChange],
    unmatched: list[LevelRule | Correction | Title | Rewrite],
) -> list[tuple[int, int, int]]:
    """Write back the blocks the rules say, and say which blocks of the document they took.

    The rules are taken in the order they are written and every one is checked on the words of the
    block as the corrections made it: a rule whose words are not the ones it says, one that covers a
    block another rule took before it and one that is not fully inside the document do nothing and
    join the rules that matched nothing. The lines of a block that is written back are given the
    ending the document uses.

    Args:
        rules: The rules, in the order they are written.
        original: The lines of the document as they were given, without their endings.
        bodies: The lines as the corrections made them, without their endings, which the blocks
            written back change.
        endings: The ending every line came with, which the blocks written back change too.
        changes: The changes made so far, in the order the lines are written.
        unmatched: The rules that matched nothing, which the rule joins when it did.

    Returns:
        list[tuple[int, int, int]]: The blocks that were written back, each one with the 0-based
            first line and the 0-based last line of the document as it was given and how many lines
            it was given.
    """
    taken: list[tuple[int, int, Rewrite]] = []
    for rule in rules:
        start, end = rule.start - 1, rule.end - 1
        if not 0 <= start <= end < len(original) or any(
            start <= last and first <= end for first, last, _ in taken
        ):
            unmatched.append(rule)
            continue
        if not _checks_out(rule, "\n".join(bodies[start : end + 1])):
            unmatched.append(rule)
            continue
        taken.append((start, end, rule))
    return _written(taken, original, bodies, endings, changes)


def _written(
    taken: list[tuple[int, int, Rewrite]],
    original: list[str],
    bodies: list[str],
    endings: list[str],
    changes: list[StructureChange],
) -> list[tuple[int, int, int]]:
    """Put the blocks the rules took where the lines they replace were.

    Args:
        taken: The blocks that were written back, with the rule that wrote them.
        original: The lines of the document as they were given, without their endings.
        bodies: The lines as the corrections made them, without their endings, which are changed.
        endings: The ending every line came with, which the blocks written back change too.
        changes: The changes made so far, in the order the lines are written.

    Returns:
        list[tuple[int, int, int]]: The same blocks with how many lines each one was given.
    """
    ending = _ending(endings)
    by_start = {start: (end, rule) for start, end, rule in taken}
    blocks: list[tuple[int, int, int]] = []
    written: list[tuple[str, str]] = []
    index = 0
    while index < len(original):
        block = by_start.get(index)
        if block is None:
            written.append((bodies[index], endings[index]))
            index += 1
            continue
        end, rule = block
        lines = _lines(rule.text)
        written.extend((line, ending) for line in lines)
        blocks.append((index, end, len(lines)))
        changes.append(
            StructureChange(
                REWRITE,
                index + 1,
                f"righe {index + 1}-{end + 1}",
                f"{len(lines)} righe",
                rule.ref,
            )
        )
        index = end + 1
    bodies[:] = [body for body, _ in written]
    endings[:] = [ending for _, ending in written]
    return blocks


def _moved(index: int, blocks: list[tuple[int, int, int]]) -> int | None:
    """Where a line of the document as it was given is now, None when a rewrite wrote over it.

    Args:
        index: The 0-based number the line has in the document as it was given.
        blocks: The blocks a rewrite wrote over, as `_rewrites` returns them.

    Returns:
        int | None: Where the line is in the lines the rules made, None when it is not there.
    """
    if any(start <= index <= end for start, end, _ in blocks):
        return None
    return _shift(index, blocks)


def _shift(point: int, blocks: list[tuple[int, int, int]]) -> int:
    """Where a point of the document as it was given is now, moved by the blocks written before it.

    Args:
        point: How many lines of the document as it was given come before the point.
        blocks: The blocks a rewrite wrote over, as `_rewrites` returns them.

    Returns:
        int: How many of the lines the rules made come before the same point.
    """
    return point + sum(lines - (end - start + 1) for start, end, lines in blocks if end < point)

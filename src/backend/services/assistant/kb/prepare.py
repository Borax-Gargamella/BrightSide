r"""The copy of the knowledge base the index is built on: normalize, select, copy, validate.

The documents are the `*.md` files written in the root of the source folder and of the folders
added to it, and every one of them goes through the steps in order: the normalization rewrites the
artefacts it knows, the structure rules give it the heading tree and the corrections they were
written for, the rules written for it keep the parts the assistant reads, and only the images what
is left references are copied with it, under the path they have in the folder the document comes
from. A document the rules exclude is left behind with the images nothing references any more, and
what the target folder holds of a previous run is removed before writing: nothing else in there is
touched.

What the preparation did is written in a report, the same on every run: the summary, a table with
one row per document and a section for each of them, with what the structure rules changed, the
parts it kept, the ones it left behind collapsed per reason, the rules that matched nothing, what
the validation found and, line by line, what the normalization rewrote and the images the original
holds, each one with the part it lies in kept or left behind. The lines of this last list are the
ones of the document as it was given, moved down by the lines an added title put in the text. The
validation runs on the prepared text once the images are in place, so an image that was left
behind is a blocking issue and not a missing file.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from services.assistant.kb.normalization import _MARKDOWN_IMAGE, Change, _split_lines, normalize
from services.assistant.kb.scope import DocumentScope, Part, Rule, ScopeResult, apply_scope
from services.assistant.kb.selection import referenced_images
from services.assistant.kb.structure import (
    CORRECTION,
    LEVEL,
    REWRITE,
    TITLE,
    TITLE_LINES,
    Correction,
    LevelRule,
    Rewrite,
    StructureChange,
    StructureResult,
    Title,
    apply_structure,
)
from services.assistant.kb.validation import _HTML_IMG_SRC, Issue, count_tokens, validate_document

IMAGES_FOLDER = "imgs"
"""The folder the images live in, under the source folder and under the target one."""

NOTHING = "nessuno"
"""What the report writes where there is nothing to list."""

NOTHING_FEMMINILE = "nessuna"
"""The same, where what is missing is feminine."""

SEPARATOR = " · "
"""What separates the pieces of a line the report writes about one part of a document."""

NOTHING_MARK = "—"
"""What the table writes where a document has nothing to report."""

LINE = "–"
"""What separates the two lines a part of a document covers."""

ARROW = "→"
"""What separates what a change found from what it put in its place."""

QUOTED = "«{}»"
"""How the report writes a text it quotes."""

IMAGE = "IMMAGINE {}"
"""What the report writes in front of the path of an image of the original document."""

KEPT = "tenuta"
"""What the report writes for a line that lies inside one of the parts the document keeps."""

DROPPED = "scartata"
"""The same, for a line that lies in one of the parts it does not keep."""

KIND_LABEL = {
    LEVEL: "LIVELLO",
    CORRECTION: "CORREZIONE",
    REWRITE: "RISCRITTURA",
    TITLE: "TITOLO",
}
"""What the report writes for each kind of change the rules of the structure made."""

RULE_LABEL = {
    LevelRule: "LIVELLO",
    Correction: "CORREZIONE",
    Title: "TITOLO",
    Rewrite: "RISCRITTURA",
}
"""What the report writes for each kind of rule of the structure, the same words of its changes."""


@dataclass(frozen=True)
class Entry:
    """One line the report writes about the normalization and the images of a document.

    Args:
        line: The 1-based line of the document as it was given, the one the change was made on or
            the image is written on.
        label: The code of the rule that fired, or the path of the image with what the report
            writes in front of it.
        kept: Whether that line lies inside one of the parts the document keeps.
    """

    line: int
    label: str
    kept: bool


@dataclass
class DocumentReport:
    """What the preparation did to one document.

    Args:
        name: The name of the file, the one it has in the source folder.
        tokens_before: The tokens of the document as it was written.
        tokens_after: The tokens of the document as it is written in the copy.
        changes: How many times each rule of the normalization fired, the ones that never did left
            out.
        kept: The parts the document keeps, in the order they are written.
        dropped: The parts it does not, in the order they are written.
        unmatched_rules: The rules that matched nothing, the ones of the selection first and then
            the ones of the structure.
        images: The images the prepared text references, as they are written in it.
        blocking: The blocking issues the validation found on the prepared text.
        warnings: The warnings it found.
        structure: What the rules of the structure changed, in the order the lines are written.
        entries: What the report lists about the normalization and the images of the document, by
            line. It is what the report writes and nothing the preparation did, so it is left out
            of the comparison.
    """

    name: str
    tokens_before: int
    tokens_after: int
    changes: dict[str, int]
    kept: list[Part]
    dropped: list[Part]
    unmatched_rules: list[Rule | LevelRule | Correction | Title | Rewrite]
    images: list[str]
    blocking: list[Issue]
    warnings: list[Issue]
    structure: list[StructureChange] = field(default_factory=list)
    entries: list[Entry] = field(default_factory=list, compare=False)


@dataclass
class PrepareReport:
    """What the preparation of the copy did, document by document.

    Args:
        documents: One report for every document written, in file name order, the excluded ones not
            here.
        excluded: The documents that were left behind, by file name, with the reason they are.
        without_rules: The documents that have no entry in the rules file, kept whole.
        missing_images: The paths the prepared texts reference that were not found under the source
            folder, in alphabetical order.
    """

    documents: list[DocumentReport]
    excluded: dict[str, str]
    without_rules: list[str]
    missing_images: list[str]

    @property
    def ok(self) -> bool:
        """Whether the preparation has nothing to say against itself.

        Returns:
            bool: True when no document has a blocking issue, no rule matched nothing and every
                image referenced is where it should be.
        """
        return (
            not self.missing_images
            and not any(document.blocking for document in self.documents)
            and not any(document.unmatched_rules for document in self.documents)
        )


def prepare_knowledge_base(
    source: Path, target: Path, scopes: dict[str, DocumentScope], added: Sequence[Path] = ()
) -> PrepareReport:
    """Write the copy of the knowledge base the source folders hold into `target`, as `scopes` say.

    Every `*.md` file in the root of `source` and of each folder of `added` is normalized, given the
    structure its rules say, reduced to the parts its rules keep and written into `target` exactly
    as it comes out; the ones with no
    entry are kept whole and said, the ones with an exclusion are left behind with the images that
    nothing references any more. Every document keeps the folder it comes from, and its images are
    the ones that folder holds under the same path; only what a previous run wrote in `target` is
    removed before writing.

    Args:
        source: The folder of the original documents.
        target: The folder the copy is written into, created when it is missing.
        scopes: The rules of every document, by file name, as `load_scope` reads them.
        added: The folders of the documents added after the first copy, read like `source`.

    Returns:
        PrepareReport: What was written, what was left behind and what the validation found.

    Raises:
        ValueError: When the same file name is written in two of the folders, before anything is
            written.
    """
    origins = _documents(source, added)
    destination = target.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    _clean(destination)

    report = PrepareReport(documents=[], excluded={}, without_rules=[], missing_images=[])
    prepared: dict[str, str] = {}
    for name, origin in origins.items():
        path = origin / name
        scope = scopes.get(name)
        text = path.read_bytes().decode("utf-8")
        if scope is not None and scope.exclude:
            report.excluded[name] = scope.exclude
            continue
        if scope is None:
            report.without_rules.append(name)
        normalized, changes = normalize(text, path.stem)
        structure = apply_structure(normalized, scope.structure if scope else None)
        result = apply_scope(structure.text, scope)
        (destination / name).write_bytes(result.text.encode("utf-8"))
        prepared[name] = result.text
        report.documents.append(_document_report(name, text, result, structure, changes))

    for document in report.documents:
        report.missing_images.extend(_copy_images(origins[document.name], destination, document))
    report.missing_images.sort()
    for document in report.documents:
        validation = validate_document(prepared[document.name], images_root=destination)
        document.blocking = validation.blocking
        document.warnings = validation.warnings
    return report


def _documents(source: Path, added: Sequence[Path]) -> dict[str, Path]:
    """Every document of every source folder, by file name, with the folder it comes from.

    Args:
        source: The folder of the original documents.
        added: The folders of the documents added after the first copy, read like `source`.

    Returns:
        dict[str, Path]: The name of every `*.md` file found, in file name order, with the folder
            its own copy lives in.

    Raises:
        ValueError: When the same file name is written in two of the folders, which one it was read
            from first and the other one are named in the message.
    """
    documents: dict[str, Path] = {}
    for root in [source.resolve(), *[folder.resolve() for folder in added]]:
        for path in sorted(root.glob("*.md")):
            if path.name in documents:
                raise ValueError(f"{path.name}: written in {documents[path.name]} and in {root}")
            documents[path.name] = root
    return dict(sorted(documents.items()))


def _document_report(
    name: str,
    text: str,
    result: ScopeResult,
    structure: StructureResult,
    changes: list[Change],
) -> DocumentReport:
    """What the preparation did to one document, the validation aside.

    Args:
        name: The name of the file.
        text: The document as it was written.
        result: What the rules left of it once the rules of the structure were done with it.
        structure: What those rules changed, and the ones of them that matched nothing.
        changes: The changes the normalization made, in the order they are written.

    Returns:
        DocumentReport: The report of the document, with no issues in it yet.
    """
    counts: dict[str, int] = {}
    for change in changes:
        counts[change.rule] = counts.get(change.rule, 0) + 1
    return DocumentReport(
        name=name,
        tokens_before=count_tokens(text),
        tokens_after=count_tokens(result.text),
        changes={code: counts[code] for code in sorted(counts)},
        kept=list(result.kept),
        dropped=list(result.dropped),
        unmatched_rules=[*result.unmatched_rules, *structure.unmatched],
        images=referenced_images(result.text),
        blocking=[],
        warnings=[],
        structure=list(structure.changes),
        entries=_entries(text, changes, structure.changes, result.kept),
    )


def _entries(
    text: str,
    changes: list[Change],
    structure: list[StructureChange],
    kept: list[Part],
) -> list[Entry]:
    """What the report lists about one document: the changes made and the images it holds.

    The changes are those of the normalization and the images are the references the document as it
    was given holds, the Markdown ones and the HTML ones alike. A line is of a part that stays when
    it lies inside one of the parts the document keeps, in the numbering of the text the selection
    was given: the lines from an added title down are further down by the lines it put in.

    Args:
        text: The document as it was written, before the normalization.
        changes: The changes the normalization made, on the lines of that text.
        structure: What the rules of the structure changed, the title they added included.
        kept: The parts the document keeps, in the numbering of the text they were chosen on.

    Returns:
        list[Entry]: The changes and the images, by line and then by what the line says.
    """
    added = next(
        (change.line for change in structure if change.kind == TITLE and not change.before), None
    )
    entries = [
        Entry(change.line, change.rule, _is_kept(change.line, added, kept)) for change in changes
    ]
    for number, line in enumerate(_split_lines(text), start=1):
        for pattern in (_MARKDOWN_IMAGE, _HTML_IMG_SRC):
            for match in pattern.finditer(line):
                label = IMAGE.format(match.group(1))
                entries.append(Entry(number, label, _is_kept(number, added, kept)))
    return sorted(entries, key=lambda entry: (entry.line, entry.label))


def _is_kept(line: int, added: int | None, kept: list[Part]) -> bool:
    """Whether a line of the document as it was given lies inside a part that stays.

    Args:
        line: The 1-based line of the document as it was written.
        added: The line the added title was put on, None when the document has no title added.
        kept: The parts the document keeps, in the numbering of the text the selection was given.

    Returns:
        bool: True when the line, moved down by what an added title put above it, is in one of the
            parts.
    """
    if added is not None and line >= added:
        line += TITLE_LINES
    return any(part.start_line <= line <= part.end_line for part in kept)


def _copy_images(root: Path, destination: Path, document: DocumentReport) -> list[str]:
    """Copy the images one document references into the copy of the knowledge base.

    Args:
        root: The folder the paths are relative to.
        destination: The folder the copy is written into.
        document: The report of the document the images belong to, with the paths it references.

    Returns:
        list[str]: The paths that were not found under the source folder, as they are written.
    """
    missing: list[str] = []
    for path in document.images:
        origin = (root / path).resolve()
        if not origin.is_relative_to(root) or not origin.is_file():
            missing.append(path)
            continue
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, target)
    return missing


def _clean(destination: Path) -> None:
    """Remove from `destination` what a previous run wrote there, and nothing else.

    Args:
        destination: The folder the copy is written into.
    """
    for path in sorted(destination.glob("*.md")):
        path.unlink()
    images = destination / IMAGES_FOLDER
    if images.is_dir():
        shutil.rmtree(images)


def write_report(report: PrepareReport, path: Path) -> None:
    """Write what the preparation did as a Markdown report, the same on every run.

    Args:
        path: The file the report is written into.
        report: What the preparation did.
    """
    path.write_text("\n".join(_report_lines(report)) + "\n", encoding="utf-8")


def _report_lines(report: PrepareReport) -> Iterator[str]:
    """The lines of the report: the summary, the table and one section per document.

    Args:
        report: What the preparation did.

    Yields:
        Iterator[str]: The lines of the report, without their ending.
    """
    yield "# Report della preparazione della base di conoscenza"
    yield ""
    yield _summary(report)
    yield ""
    yield "| Documento | Token prima | Token dopo | Normalizzazione | Parti tenute | Avvisi |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: |"
    for document in report.documents:
        changes = SEPARATOR.join(f"{code}: {count}" for code, count in document.changes.items())
        yield (
            f"| {document.name} | {document.tokens_before} | {document.tokens_after} | "
            f"{changes or NOTHING_MARK} | {len(document.kept)} | {len(document.warnings)} |"
        )
    yield ""
    yield from _list_section("Documenti senza regole", report.without_rules, NOTHING)
    yield from _list_section("Immagini mancanti", report.missing_images, NOTHING_FEMMINILE)
    for document in report.documents:
        yield from _document_lines(document)


def _summary(report: PrepareReport) -> str:
    """The single line the report opens with, with the numbers of the whole preparation.

    Args:
        report: What the preparation did.

    Returns:
        str: The line.
    """
    documents = report.documents
    before = sum(document.tokens_before for document in documents)
    after = sum(document.tokens_after for document in documents)
    copied = sum(len(document.images) for document in documents) - len(report.missing_images)
    blocking = sum(len(document.blocking) for document in documents)
    unmatched = sum(len(document.unmatched_rules) for document in documents)
    excluded = "; ".join(f"{name}: {reason}" for name, reason in report.excluded.items())
    suffix = f" ({excluded})" if excluded else ""
    return " ".join(
        [
            f"Documenti scritti: {len(documents)}.",
            f"Esclusi: {len(report.excluded)}{suffix}.",
            f"Token: {before} → {after}.",
            f"Immagini: {copied}.",
            f"Immagini mancanti: {len(report.missing_images)}.",
            f"Problemi bloccanti: {blocking}.",
            f"Regole senza corrispondenza: {unmatched}.",
        ]
    )


def _list_section(title: str, items: list[str], nothing: str) -> Iterator[str]:
    """A section of the report that lists things, or says that there are none.

    Args:
        title: The title of the section.
        items: The things to list, in the order the report lists them.
        nothing: What to write when there is nothing to list.

    Yields:
        Iterator[str]: The lines of the section, without their ending.
    """
    yield f"## {title}"
    yield ""
    for item in items or [nothing]:
        yield f"- {item}"
    yield ""


def _document_lines(document: DocumentReport) -> Iterator[str]:
    """The section of the report that tells what happened to one document.

    Args:
        document: The report of the document.

    Yields:
        Iterator[str]: The lines of the section, without their ending.
    """
    yield f"## {document.name}"
    yield ""
    yield from _structure_lines(document)
    yield from _parts_section("Parti tenute", [(part, [part]) for part in document.kept], NOTHING)
    yield from _parts_section("Parti lasciate", _collapsed(document.dropped), NOTHING)
    yield "### Regole senza corrispondenza"
    yield ""
    for rule in document.unmatched_rules or [None]:
        yield f"- {NOTHING}" if rule is None else _unmatched_line(rule)
    yield ""
    yield "### Problemi"
    yield ""
    for issue in [*document.blocking, *document.warnings] or [None]:
        if issue is None:
            yield f"- {NOTHING}"
        else:
            yield f"- {issue.code}{SEPARATOR}riga {issue.line or '-'}{SEPARATOR}{issue.detail}"
    yield ""
    yield from _normalization_lines(document)


def _normalization_lines(document: DocumentReport) -> Iterator[str]:
    """The section of the report that lists the changes made and the images of one document.

    Args:
        document: The report of the document.

    Yields:
        Iterator[str]: The lines of the section, without their ending.
    """
    yield "### Normalizzazione e immagini"
    yield ""
    for entry in document.entries or [None]:
        if entry is None:
            yield f"- {NOTHING_FEMMINILE}"
            continue
        yield (
            f"- riga {entry.line}{SEPARATOR}{entry.label}{SEPARATOR}"
            f"{KEPT if entry.kept else DROPPED}"
        )
    yield ""


def _structure_lines(document: DocumentReport) -> Iterator[str]:
    """The section of the report that lists what the rules of the structure did to the document.

    Args:
        document: The report of the document.

    Yields:
        Iterator[str]: The lines of the section, without their ending.
    """
    yield "### Struttura"
    yield ""
    for change in document.structure or [None]:
        if change is None:
            yield f"- {NOTHING_FEMMINILE}"
            continue
        yield (
            f"- riga {change.line}{SEPARATOR}{KIND_LABEL[change.kind]}{SEPARATOR}"
            f"{QUOTED.format(change.before)} {ARROW} {QUOTED.format(change.after)}"
            f"{SEPARATOR}{change.ref}"
        )
    yield ""


def _unmatched_line(rule: Rule | LevelRule | Correction | Title | Rewrite) -> str:
    """The line the report writes for a rule that matched nothing.

    The rules of the selection are written as they always were, with what they select and their
    reference. The rules of the structure are written with the name of the change they would have
    made and the line, the block, the pattern or the text they were written on.

    Args:
        rule: The rule, one of the selection or one of the structure.

    Returns:
        str: The line of the report, with the reference of the rule at the end.
    """
    if isinstance(rule, Rule):
        return f"- {rule.kind}: {rule.ref}"
    return f"- {RULE_LABEL[type(rule)]}{SEPARATOR}{_address(rule)}{SEPARATOR}{rule.ref}"


def _address(rule: LevelRule | Correction | Title | Rewrite) -> str:
    """The line, the block, the pattern or the text a rule of the structure was written on.

    Args:
        rule: The rule, one of the four the structure is made of.

    Returns:
        str: The lines of the block when it is a rewrite, the line it names when it names one, the
            pattern or the text it was written with.
    """
    if isinstance(rule, Rewrite):
        return f"righe {rule.start}-{rule.end}"
    if rule.line is not None:
        return f"riga {rule.line}"
    return QUOTED.format(rule.match if isinstance(rule, LevelRule) else rule.add)


def _parts_section(
    title: str, groups: list[tuple[Part, list[Part]]], nothing: str
) -> Iterator[str]:
    """A section of the report that lists the parts of a document, one line per reason.

    Args:
        title: The title of the section.
        groups: The parts, each one with the parts that share its reason.
        nothing: What to write when there is no part to list.

    Yields:
        Iterator[str]: The lines of the section, without their ending.
    """
    yield f"### {title}"
    yield ""
    for part, group in groups or [(None, [])]:
        if part is None:
            yield f"- {nothing}"
            continue
        ranges = ", ".join(f"{part.start_line}{LINE}{part.end_line}" for part in group)
        path = SEPARATOR.join(part.heading_path) or NOTHING_MARK
        yield f"- righe {ranges}{SEPARATOR}{path}{SEPARATOR}{part.reason}"
    yield ""


def _collapsed(parts: list[Part]) -> list[tuple[Part, list[Part]]]:
    """The parts grouped per reason, in the order their reasons first appear.

    Args:
        parts: The parts, in the order they are written.

    Returns:
        list: One entry for every reason, with the first part of the group and all its parts.
    """
    groups: dict[str, list[Part]] = {}
    for part in parts:
        groups.setdefault(part.reason, []).append(part)
    return [(group[0], group) for group in groups.values()]

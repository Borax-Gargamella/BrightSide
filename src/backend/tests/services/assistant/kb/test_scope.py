"""The parts of a document the assistant keeps, chosen by the rules written for it.

The engine never rewrites what it keeps: the lines it gives back are the same bytes, in the same
order, with the line endings the input has. What it takes away is reported, part by part, with the
rule that took it away, and so is every rule that matched nothing. The front matter is always kept
and is never a block for the rules, so it is never a part of the report.

A document may be excluded from the knowledge base as a whole; the reason says why, like a rule's
reference, and reading it is all the rules file does: the exclusion is applied by the preparation.

The tests are written on the rules, not on the code: the expected text and the expected report of
every test are what the rules say, written down before the engine was written.
"""

from pathlib import Path

import pytest

from services.assistant.kb.scope import DocumentScope, Noise, Part, Rule, apply_scope, load_scope
from services.assistant.kb.structure import (
    Correction,
    Difference,
    LevelRule,
    Rewrite,
    Structure,
    Title,
)


def keep(
    ref: str,
    *,
    heading: tuple[str, ...] | None = None,
    range_from: str | None = None,
    range_to: str | None = None,
    within: tuple[str, ...] | None = None,
) -> Rule:
    """A keep rule, as the tests write it."""
    return Rule("keep", ref, heading, range_from, range_to, within)


def drop(
    ref: str,
    *,
    heading: tuple[str, ...] | None = None,
    range_from: str | None = None,
    range_to: str | None = None,
    within: tuple[str, ...] | None = None,
) -> Rule:
    """A drop rule, as the tests write it."""
    return Rule("drop", ref, heading, range_from, range_to, within)


SECTION = "# 1. LA DETRAZIONE\n\nTesto della detrazione.\n\n# 2. Le spese\n\nAltro testo.\n"
"""Two chapters of a document, the first one kept by a heading prefix."""

THREE_CHAPTERS = (
    "# Guida\n"
    "\n"
    "## 1. La detrazione\n"
    "\n"
    "Testo tenuto.\n"
    "\n"
    "## 2. Le esclusioni\n"
    "\n"
    "Testo da escludere.\n"
    "\n"
    "## 3. Altre spese\n"
    "\n"
    "Testo tenuto ancora.\n"
)
"""A document with three chapters, used to drop the middle one."""

THREE_LEVELS = (
    "# Guida\n"
    "\n"
    "## 1. Le spese\n"
    "\n"
    "### 1.1 Detrazione al 50%\n"
    "\n"
    "Testo da tenere.\n"
    "\n"
    "## 2. Altro\n"
    "\n"
    "Testo da lasciare.\n"
)
"""A document with three heading levels: the kept paragraph sits under two ancestors."""

RANGE_DOCUMENT = (
    "# Art. 16-bis\n"
    "\n"
    "## Detrazioni\n"
    "\n"
    "Testo dell'articolo sulla detrazione.\n"
    "\n"
    "<table>\n"
    "<tr><td>cella</td></tr>\n"
    "</table>\n"
    "\n"
    "## Altre spese\n"
    "\n"
    "Testo finale.\n"
)
"""A document where a range of blocks is taken between two text anchors."""

HEADERS = "Ministero della transizione ecologica"
"""The line the page headers of a document are all made of."""

REPEATED = (
    f"# Guida\n\n{HEADERS}\n\nTesto uno.\n\n{HEADERS}\n\nTesto due.\n\n{HEADERS}\n\n{HEADERS}\n"
)
"""A document with a page header repeated four times, on a single line each time."""

TABLE_OF_CONTENTS = (
    "# Guida\n"
    "\n"
    "## Sommario\n"
    "\n"
    "Capitolo 1 .................... 3\n"
    "Capitolo 2 .................... 7\n"
    "\n"
    "## 1. La detrazione\n"
    "\n"
    "Testo da tenere.\n"
    "\n"
    "Indice dei contenuti\n"
    "Capitolo 1 .................... 3\n"
    "Capitolo 2 .................... 7\n"
)
"""A document with a table of contents under a heading and one written as a paragraph."""

FRONT_PAGE = (
    "---\n"
    "titolo: Guida\n"
    "---\n"
    "\n"
    "Copertina del documento.\n"
    "\n"
    "Ente erogatore.\n"
    "\n"
    "# Guida\n"
    "\n"
    "Testo da tenere.\n"
)
"""A document whose first two paragraphs sit before its first heading."""

WHOLE_DOCUMENT = (
    "# Guida\n\nTesto da tenere.\n\n| Colonna | Valore |\n| --- | --- |\n| riga | x |\n"
)
"""A document with nothing to take away: heading, paragraph and table."""

CRLF_DOCUMENT = (
    "---\r\n"
    "titolo: Guida\r\n"
    "---\r\n"
    "\r\n"
    "# 1. La detrazione\r\n"
    "\r\n"
    "Testo  con   spazi   strani.\r\n"
    "\r\n"
    "<table>\r\n"
    "<tr><td>$P_{cc} = \\text{quota}$</td></tr>\r\n"
    "</table>\r\n"
    "\r\n"
    "# 2. Da escludere\r\n"
    "\r\n"
    "Testo escluso.\r\n"
    "\r\n"
    "# 3. Da tenere\r\n"
    "\r\n"
    "Testo tenuto ancora.\r\n"
)
"""A document with CRLF endings, odd spacing, an HTML table and a LaTeX-like span."""

CRLF_KEPT = (
    "---\r\n"
    "titolo: Guida\r\n"
    "---\r\n"
    "\r\n"
    "# 1. La detrazione\r\n"
    "\r\n"
    "Testo  con   spazi   strani.\r\n"
    "\r\n"
    "<table>\r\n"
    "<tr><td>$P_{cc} = \\text{quota}$</td></tr>\r\n"
    "</table>\r\n"
    "\r\n"
    "# 3. Da tenere\r\n"
    "\r\n"
    "Testo tenuto ancora.\r\n"
)
"""What `CRLF_DOCUMENT` gives back when the second chapter is dropped: the front matter and the
two chapters, byte for byte as they are written, with one blank line in place of the
chapter gone."""


def test_scope_keeps_section_by_heading_prefix():
    scope = DocumentScope(keep=(keep("cap. 1", heading=("1.",)),), drop=(), noise=Noise())

    result = apply_scope(SECTION, scope)

    assert result.text == "# 1. LA DETRAZIONE\n\nTesto della detrazione.\n"
    assert result.kept == [Part(("1. LA DETRAZIONE",), 1, 3, "cap. 1")]
    assert result.dropped == [Part(("2. Le spese",), 5, 7, "not_selected")]
    assert result.unmatched_rules == []
    assert result.whole is False


def test_scope_keeps_range_between_anchors():
    scope = DocumentScope(
        keep=(
            keep(
                "dall'articolo ad altre spese", range_from="dell'articolo", range_to="Altre spese"
            ),
        ),
        drop=(),
        noise=Noise(),
    )

    result = apply_scope(RANGE_DOCUMENT, scope)

    assert result.text == (
        "# Art. 16-bis\n"
        "\n"
        "## Detrazioni\n"
        "\n"
        "Testo dell'articolo sulla detrazione.\n"
        "\n"
        "<table>\n"
        "<tr><td>cella</td></tr>\n"
        "</table>\n"
    )
    assert result.kept == [
        Part(("Art. 16-bis",), 1, 3, "ancestor"),
        Part(("Art. 16-bis", "Detrazioni"), 5, 9, "dall'articolo ad altre spese"),
    ]
    assert result.dropped == [Part(("Art. 16-bis", "Altre spese"), 11, 13, "not_selected")]
    assert result.unmatched_rules == []


WITHIN_DOCUMENT = (
    "# Premessa\n"
    "\n"
    "Si cita l'Art. 1 e l'Art. 2.\n"
    "\n"
    "Altro testo della premessa.\n"
    "\n"
    "# Articoli\n"
    "\n"
    "Art. 1\n"
    "\n"
    "Primo comma.\n"
    "\n"
    "Art. 2\n"
    "\n"
    "Secondo comma.\n"
)
"""Anchors that occur both before a section and inside it."""


def test_scope_range_within_heading_stops_at_end_anchor():
    scope = DocumentScope(
        keep=(keep("art. 1", range_from="Art. 1", range_to="Art. 2", within=("Articoli",)),),
        drop=(),
        noise=Noise(),
    )

    result = apply_scope(WITHIN_DOCUMENT, scope)

    assert result.text == "# Articoli\n\nArt. 1\n\nPrimo comma.\n"
    assert result.kept == [
        Part(("Articoli",), 7, 7, "ancestor"),
        Part(("Articoli",), 9, 11, "art. 1"),
    ]
    assert result.dropped == [
        Part(("Premessa",), 1, 5, "not_selected"),
        Part(("Articoli",), 13, 15, "not_selected"),
    ]
    assert result.unmatched_rules == []


def test_scope_drop_wins_over_keep():
    scope = DocumentScope(
        keep=(keep("tutto il documento", heading=("Guida",)),),
        drop=(drop("escludere il cap. 2", heading=("Guida", "2.")),),
        noise=Noise(),
    )

    result = apply_scope(THREE_CHAPTERS, scope)

    assert result.text == (
        "# Guida\n"
        "\n"
        "## 1. La detrazione\n"
        "\n"
        "Testo tenuto.\n"
        "\n"
        "## 3. Altre spese\n"
        "\n"
        "Testo tenuto ancora.\n"
    )
    assert result.kept == [
        Part(("Guida",), 1, 5, "tutto il documento"),
        Part(("Guida", "3. Altre spese"), 11, 13, "tutto il documento"),
    ]
    assert result.dropped == [Part(("Guida", "2. Le esclusioni"), 7, 9, "escludere il cap. 2")]
    assert result.unmatched_rules == []


def test_scope_keeps_ancestor_headings():
    scope = DocumentScope(
        keep=(keep("paragrafo 1.1", heading=("Guida", "1.", "1.1")),), drop=(), noise=Noise()
    )

    result = apply_scope(THREE_LEVELS, scope)

    assert result.text == (
        "# Guida\n\n## 1. Le spese\n\n### 1.1 Detrazione al 50%\n\nTesto da tenere.\n"
    )
    assert result.kept == [
        Part(("Guida",), 1, 3, "ancestor"),
        Part(("Guida", "1. Le spese", "1.1 Detrazione al 50%"), 5, 7, "paragrafo 1.1"),
    ]
    assert result.dropped == [Part(("Guida", "2. Altro"), 9, 11, "not_selected")]

    with_rule = DocumentScope(
        keep=(keep("paragrafo 1.1", heading=("Guida", "1.", "1.1")),),
        drop=(
            drop("il titolo del paragrafo", range_from="1. Le spese", range_to="1.1 Detrazione"),
        ),
        noise=Noise(),
    )

    result = apply_scope(THREE_LEVELS, with_rule)

    assert result.text == "# Guida\n\n### 1.1 Detrazione al 50%\n\nTesto da tenere.\n"
    assert result.kept == [
        Part(("Guida",), 1, 1, "ancestor"),
        Part(("Guida", "1. Le spese", "1.1 Detrazione al 50%"), 5, 7, "paragrafo 1.1"),
    ]
    assert result.dropped == [
        Part(("Guida", "1. Le spese"), 3, 3, "il titolo del paragrafo"),
        Part(("Guida", "2. Altro"), 9, 11, "not_selected"),
    ]


def test_scope_removes_repeated_page_headers():
    scope = DocumentScope(keep=(), drop=(), noise=Noise(False, 3, False))

    result = apply_scope(REPEATED, scope)

    assert result.text == "# Guida\n\nTesto uno.\n\nTesto due.\n"
    assert result.kept == [
        Part(("Guida",), 1, 1, "whole"),
        Part(("Guida",), 5, 5, "whole"),
        Part(("Guida",), 9, 9, "whole"),
    ]
    assert result.dropped == [
        Part(("Guida",), 3, 3, "repeated_line"),
        Part(("Guida",), 7, 7, "repeated_line"),
        Part(("Guida",), 11, 13, "repeated_line"),
    ]
    assert result.whole is False


def test_scope_reports_unmatched_rule():
    scope = DocumentScope(
        keep=(keep("cap. 1", heading=("Guida", "1.")), keep("cap. 9", heading=("Guida", "9."))),
        drop=(drop("cap. 7", heading=("Guida", "7.")),),
        noise=Noise(),
    )

    result = apply_scope(THREE_CHAPTERS, scope)

    assert result.text == "# Guida\n\n## 1. La detrazione\n\nTesto tenuto.\n"
    assert result.kept == [
        Part(("Guida",), 1, 1, "ancestor"),
        Part(("Guida", "1. La detrazione"), 3, 5, "cap. 1"),
    ]
    assert result.dropped == [
        Part(("Guida", "2. Le esclusioni"), 7, 13, "not_selected"),
    ]
    assert result.unmatched_rules == [
        Rule("keep", "cap. 9", ("Guida", "9."), None, None, None),
        Rule("drop", "cap. 7", ("Guida", "7."), None, None, None),
    ]


def test_scope_does_not_rewrite_kept_blocks():
    scope = DocumentScope(
        keep=(keep("cap. 1", heading=("1.",)), keep("cap. 3", heading=("3.",))),
        drop=(drop("cap. 2", heading=("2.",)),),
        noise=Noise(),
    )

    result = apply_scope(CRLF_DOCUMENT, scope)

    assert result.text == CRLF_KEPT
    assert result.kept == [
        Part(("1. La detrazione",), 5, 11, "cap. 1"),
        Part(("3. Da tenere",), 17, 19, "cap. 3"),
    ]
    assert result.dropped == [Part(("2. Da escludere",), 13, 15, "cap. 2")]
    assert result.unmatched_rules == []


def test_scope_document_without_rules_is_kept_whole_and_reported():
    result = apply_scope(WHOLE_DOCUMENT, None)

    assert result.text == WHOLE_DOCUMENT
    assert result.kept == [Part(("Guida",), 1, 7, "whole")]
    assert result.dropped == []
    assert result.unmatched_rules == []
    assert result.whole is True

    empty = apply_scope(WHOLE_DOCUMENT, DocumentScope(keep=(), drop=(), noise=Noise()))

    assert empty.text == WHOLE_DOCUMENT
    assert empty.kept == [Part(("Guida",), 1, 7, "whole")]
    assert empty.dropped == []
    assert empty.whole is True


def test_scope_drops_table_of_contents():
    scope = DocumentScope(keep=(), drop=(), noise=Noise(True, None, False))

    result = apply_scope(TABLE_OF_CONTENTS, scope)

    assert result.text == "# Guida\n\n## 1. La detrazione\n\nTesto da tenere.\n"
    assert result.kept == [
        Part(("Guida",), 1, 1, "whole"),
        Part(("Guida", "1. La detrazione"), 8, 10, "whole"),
    ]
    assert result.dropped == [
        Part(("Guida", "Sommario"), 3, 6, "toc"),
        Part(("Guida", "1. La detrazione"), 12, 14, "toc"),
    ]


def test_scope_drops_front_page():
    scope = DocumentScope(keep=(), drop=(), noise=Noise(False, None, True))

    result = apply_scope(FRONT_PAGE, scope)

    assert result.text == "---\ntitolo: Guida\n---\n\n# Guida\n\nTesto da tenere.\n"
    assert result.kept == [Part(("Guida",), 9, 11, "whole")]
    assert result.dropped == [Part((), 5, 7, "front_page")]


def test_load_scope_reads_rules(tmp_path: Path):
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        "documents:\n"
        "  09_AdE_Guida.md:\n"
        "    keep:\n"
        '      - ref: "Parti da indicizzare: cap. 1 e 2"\n'
        '        heading: ["1. LA DETRAZIONE"]\n'
        '      - ref: "art. 16-bis c. 1, alinea e lett. h"\n'
        '        range: {from: "1. Dall\'imposta lorda", to: "i) relativi"}\n'
        '        within: ["Art. 16-bis"]\n'
        "    drop:\n"
        '      - ref: "escludere capp. 3-6"\n'
        '        heading: ["3."]\n'
        "    noise:\n"
        "      drop_toc: true\n"
        "      drop_repeated_lines: {min_repeats: 3}\n"
        "      drop_front_page: false\n"
        "  12_ENEA_Guida.md:\n"
        "    noise:\n"
        "      drop_repeated_lines: {min_repeats: 5}\n",
        encoding="utf-8",
    )

    assert load_scope(path) == {
        "09_AdE_Guida.md": DocumentScope(
            keep=(
                Rule(
                    "keep",
                    "Parti da indicizzare: cap. 1 e 2",
                    ("1. LA DETRAZIONE",),
                    None,
                    None,
                    None,
                ),
                Rule(
                    "keep",
                    "art. 16-bis c. 1, alinea e lett. h",
                    None,
                    "1. Dall'imposta lorda",
                    "i) relativi",
                    ("Art. 16-bis",),
                ),
            ),
            drop=(Rule("drop", "escludere capp. 3-6", ("3.",), None, None, None),),
            noise=Noise(True, 3, False),
        ),
        "12_ENEA_Guida.md": DocumentScope(keep=(), drop=(), noise=Noise(False, 5, False)),
    }


INVALID_RULES = [
    ('ref: "r"\n        heading: ["a"]\n        range: {from: "x"}', "both"),
    ('ref: "r"', "none"),
    ('ref: ""\n        heading: ["a"]', "empty"),
    ('ref: "r"\n        heading: ["a"]\n        selettore: ["b"]', "unknown"),
]
"""The rules `load_scope` refuses: two selectors, no selector, no ref, an unknown key."""


@pytest.mark.parametrize(
    "rule", [rule for rule, _ in INVALID_RULES], ids=[name for _, name in INVALID_RULES]
)
def test_load_scope_rejects_invalid_rule(tmp_path: Path, rule: str):
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        f"documents:\n  09_AdE_Guida.md:\n    keep:\n      - {rule}\n", encoding="utf-8"
    )

    with pytest.raises(ValueError) as error:
        load_scope(path)

    assert "09_AdE_Guida.md" in str(error.value)
    assert "rule 0" in str(error.value)


def test_load_scope_reads_exclusion(tmp_path: Path):
    """An entry may exclude its document from the knowledge base, with the reason it comes from."""
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        "documents:\n"
        "  09_AdE_Guida.md:\n"
        '    exclude: "decisione 01/12/2026: fuori dalla base di conoscenza"\n'
        "    noise: {}\n",
        encoding="utf-8",
    )

    assert load_scope(path) == {
        "09_AdE_Guida.md": DocumentScope(
            keep=(),
            drop=(),
            noise=Noise(),
            exclude="decisione 01/12/2026: fuori dalla base di conoscenza",
        )
    }


def test_load_scope_keeps_no_exclusion_when_the_entry_has_none(tmp_path: Path):
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        "documents:\n  09_AdE_Guida.md:\n    noise: {}\n  12_ENEA_Guida.md: {}\n",
        encoding="utf-8",
    )

    assert load_scope(path) == {
        "09_AdE_Guida.md": DocumentScope(keep=(), drop=(), noise=Noise()),
        "12_ENEA_Guida.md": DocumentScope(keep=(), drop=(), noise=Noise()),
    }


INVALID_EXCLUSIONS = [('""', "empty"), ('"   "', "blank"), ("[decisione]", "not-a-text")]
"""The exclusions `load_scope` refuses: no reason, a blank one, something that is not a text."""


@pytest.mark.parametrize(
    "exclusion",
    [exclusion for exclusion, _ in INVALID_EXCLUSIONS],
    ids=[name for _, name in INVALID_EXCLUSIONS],
)
def test_load_scope_rejects_empty_exclusion(tmp_path: Path, exclusion: str):
    path = tmp_path / "kb_scope.yaml"
    path.write_text(f"documents:\n  09_AdE_Guida.md:\n    exclude: {exclusion}\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        load_scope(path)

    assert "09_AdE_Guida.md" in str(error.value)
    assert "exclude" in str(error.value)


def test_load_scope_reads_structure(tmp_path: Path):
    """An entry of the file writes the levels, the corrections and the title of its document."""
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        "documents:\n"
        "  09_AdE_Guida.md:\n"
        "    title: {line: 7, text: 'DECRETO LEGISLATIVO 25 novembre 2024',"
        ' ref: "decisione 01/12/2026: titolo dell\'atto"}\n'
        "    levels:\n"
        '      - {line: 9, text: "IL PRESIDENTE DELLA REPUBBLICA", level: 0,'
        ' ref: "rumore: formula di rito"}\n'
        "      - {match: 'Art\\. \\d+(-[a-z]+)?', level: 3, ref: 'struttura: articoli'}\n"
        "    corrections:\n"
        '      - {line: 120, before: "l0 kW", after: "10 kW", ref: "PDF p. 12"}\n',
        encoding="utf-8",
    )

    assert load_scope(path) == {
        "09_AdE_Guida.md": DocumentScope(
            keep=(),
            drop=(),
            noise=Noise(),
            structure=Structure(
                levels=(
                    LevelRule(
                        "rumore: formula di rito", 0, 9, "IL PRESIDENTE DELLA REPUBBLICA", None
                    ),
                    LevelRule("struttura: articoli", 3, None, None, r"Art\. \d+(-[a-z]+)?"),
                ),
                corrections=(Correction("PDF p. 12", 120, "l0 kW", "10 kW"),),
                title=Title(
                    "decisione 01/12/2026: titolo dell'atto",
                    7,
                    "DECRETO LEGISLATIVO 25 novembre 2024",
                    None,
                ),
            ),
        )
    }


INVALID_STRUCTURE = [
    ("levels:\n      - {line: 9, text: 'x', level: 0}", "rule 0 has no ref"),
    (
        "levels:\n      - {line: 9, text: 'x', match: 'x', level: 1, ref: 'r'}",
        "has both a line and a pattern",
    ),
    ("levels:\n      - {level: 1, ref: 'r'}", "has neither a line nor a pattern"),
    ("levels:\n      - {line: 9, level: 1, ref: 'r'}", "has a line with no text to check"),
    ("levels:\n      - {line: 9, text: 'x', level: 7, ref: 'r'}", "has a level outside 0 to 6"),
    ("levels:\n      - {match: '[', level: 3, ref: 'r'}", "has a pattern that does not compile"),
    (
        "levels:\n      - {line: 9, text: 'x', level: 1, ref: 'r', extra: 1}",
        "rule 0 has the unknown key extra",
    ),
    ("corrections:\n      - {line: 3, before: 'a', after: 'b'}", "rule 0 has no ref"),
    (
        "corrections:\n      - {line: 3, before: 'a', after: 'b', ref: 'decisione'}",
        "does not cite the original",
    ),
    ("corrections:\n      - {before: 'a', after: 'b', ref: 'PDF p. 12'}", "has no line"),
    ("corrections:\n      - {line: 3, after: 'b', ref: 'PDF p. 12'}", "no before"),
    ("corrections:\n      - {line: 3, before: 'a', ref: 'PDF p. 12'}", "no after"),
    (
        "corrections:\n      - {line: 3, before: \"a\\nb\", after: 'b', ref: 'PDF p. 12'}",
        "has a text with a line break in it",
    ),
    ("title: {line: 3, text: 'x', add: 'y', ref: 'r'}", "has both a line and a text to add"),
    ("title: {ref: 'r'}", "has neither a line nor a text to add"),
    ("title: {line: 3, ref: 'r'}", "has a line with no text to check"),
    ("title: {add: 'y'}", "title has no ref"),
    ("structure: {}", "entry has the unknown key structure"),
]
"""The structure entries `load_scope` refuses, each one with what the error says about it."""


@pytest.mark.parametrize(
    "entry,message", INVALID_STRUCTURE, ids=[name for _, name in INVALID_STRUCTURE]
)
def test_load_scope_rejects_invalid_structure(tmp_path: Path, entry: str, message: str):
    path = tmp_path / "kb_scope.yaml"
    path.write_text(f"documents:\n  09_AdE_Guida.md:\n    {entry}\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        load_scope(path)

    assert "09_AdE_Guida.md" in str(error.value)
    assert message in str(error.value)


def test_load_scope_reads_the_count_of_a_correction(tmp_path: Path):
    """A correction may say how many times its text is written on the line it names."""
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        "documents:\n"
        "  09_AdE_Guida.md:\n"
        "    corrections:\n"
        '      - {line: 120, before: "l0 kW", after: "10 kW", ref: "PDF p. 12", count: 2}\n',
        encoding="utf-8",
    )

    assert load_scope(path) == {
        "09_AdE_Guida.md": DocumentScope(
            keep=(),
            drop=(),
            noise=Noise(),
            structure=Structure(
                levels=(),
                corrections=(Correction("PDF p. 12", 120, "l0 kW", "10 kW", 2),),
                title=None,
            ),
        )
    }


INVALID_COUNTS = [
    ("{line: 3, before: 'a', after: 'b', ref: 'PDF p. 12', count: 0}", "count"),
    ("{line: 3, before: 'a', after: 'b', ref: 'PDF p. 12', count: 'due'}", "count"),
    ("{line: 3, before: 'a', after: 'b', ref: 'PDF p. 12', count: 1.5}", "count"),
]
"""The counts `load_scope` refuses on a correction: none, not a number, not a whole one."""


@pytest.mark.parametrize(
    "rule", [rule for rule, _ in INVALID_COUNTS], ids=[name for _, name in INVALID_COUNTS]
)
def test_load_scope_rejects_a_correction_count_that_is_not_whole(tmp_path: Path, rule: str):
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        f"documents:\n  09_AdE_Guida.md:\n    corrections:\n      - {rule}\n", encoding="utf-8"
    )

    with pytest.raises(ValueError) as error:
        load_scope(path)

    assert "09_AdE_Guida.md" in str(error.value)
    assert "rule 0" in str(error.value)
    assert "count" in str(error.value)


REWRITE_FILE = "blocco.md"
"""The name of the file of the block, in the `rewrites` folder next to the file of the rules."""

REWRITE_TEXT = "# Art. 10\n\nTesto con 10 kW.\n"
"""A block a person wrote back by hand, as the file that holds it is written."""

REWRITE_RULE = (
    "{start: 3, end: 5, file: 'blocco.md', ref: 'PDF p. 12', "
    "differences: [{before: 'l0 kW', after: '10 kW', ref: 'PDF p. 12'}]}"
)
"""A rewrite with the lines it covers, the file its block is written in and its difference."""


def rewrite_scope(tmp_path: Path, rule: str) -> Path:
    """The file of the rules with the one rewrite rule these tests are written on."""
    (tmp_path / "rewrites").mkdir()
    (tmp_path / "rewrites" / REWRITE_FILE).write_text(REWRITE_TEXT, encoding="utf-8")
    path = tmp_path / "kb_scope.yaml"
    path.write_text(
        f"documents:\n  09_AdE_Guida.md:\n    rewrites:\n      - {rule}\n", encoding="utf-8"
    )
    return path


def test_load_scope_reads_a_rewrite(tmp_path: Path):
    """A rewrite names a file of the `rewrites` folder, the lines it covers and its differences."""
    path = rewrite_scope(tmp_path, REWRITE_RULE)

    assert load_scope(path) == {
        "09_AdE_Guida.md": DocumentScope(
            keep=(),
            drop=(),
            noise=Noise(),
            structure=Structure(
                levels=(),
                corrections=(),
                title=None,
                rewrites=(
                    Rewrite(
                        "PDF p. 12",
                        3,
                        5,
                        REWRITE_TEXT,
                        (Difference("PDF p. 12", "l0 kW", "10 kW"),),
                    ),
                ),
            ),
        )
    }


def test_load_scope_reads_a_rewrite_with_no_differences(tmp_path: Path):
    """A rewrite that allows nothing has no differences, and its file is read all the same."""
    path = rewrite_scope(tmp_path, "{start: 1, end: 3, file: 'blocco.md', ref: 'struttura: art.'}")

    assert load_scope(path) == {
        "09_AdE_Guida.md": DocumentScope(
            keep=(),
            drop=(),
            noise=Noise(),
            structure=Structure(
                levels=(),
                corrections=(),
                title=None,
                rewrites=(Rewrite("struttura: art.", 1, 3, REWRITE_TEXT),),
            ),
        )
    }


INVALID_REWRITES = [
    ("{start: 3, end: 5, ref: 'PDF p. 12'}", "no file"),
    ("{start: 3, end: 5, file: '', ref: 'PDF p. 12'}", "no file"),
    ("{start: 3, end: 5, file: 'altro/blocco.md', ref: 'PDF p. 12'}", "not a name"),
    ("{start: 3, end: 5, file: '../blocco.md', ref: 'PDF p. 12'}", "not a name"),
    ("{start: 3, end: 5, file: 'lontano.md', ref: 'PDF p. 12'}", "is not in the folder"),
    ("{start: 5, end: 3, file: 'blocco.md', ref: 'PDF p. 12'}", "start after its end"),
    ("{start: 0, end: 5, file: 'blocco.md', ref: 'PDF p. 12'}", "not a whole number"),
    ("{start: 3, end: 5, file: 'blocco.md', ref: ''}", "no ref"),
    ("{start: 3, end: 5, file: 'blocco.md', ref: 'r', extra: 1}", "unknown key extra"),
    (
        "{start: 3, end: 5, file: 'blocco.md', ref: 'r',"
        " differences: [{before: 'a', after: 'b', ref: 'decisione'}]}",
        "does not cite the original",
    ),
    (
        "{start: 3, end: 5, file: 'blocco.md', ref: 'r',"
        " differences: [{before: 1, ref: 'PDF p. 12'}]}",
        "a difference text that is not one",
    ),
]
"""The rewrites `load_scope` refuses: no file, a file that is not a name of the folder or is not
there, lines that are not lines, no reference, an unknown key, a difference that does not cite."""


@pytest.mark.parametrize(
    "rule,message", INVALID_REWRITES, ids=[name for _, name in INVALID_REWRITES]
)
def test_load_scope_rejects_invalid_rewrite(tmp_path: Path, rule: str, message: str):
    path = rewrite_scope(tmp_path, rule)

    with pytest.raises(ValueError) as error:
        load_scope(path)

    assert "09_AdE_Guida.md" in str(error.value)
    assert "rule 0" in str(error.value)
    assert message in str(error.value)

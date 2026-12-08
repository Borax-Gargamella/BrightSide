"""The heading tree and the OCR corrections the documents are given before the index is built.

Every rule is checked on its own, with the exact text it gives back and the exact list of changes
it logs: a rule works on the line it was written on, and a rule whose guard does not match reports
itself and changes nothing. The tests are written on the rules, not on the code.
"""

from services.assistant.kb.structure import (
    CORRECTION,
    EMPTY,
    LEVEL,
    REWRITE,
    TITLE,
    Correction,
    Difference,
    LevelRule,
    Rewrite,
    Structure,
    StructureChange,
    StructureResult,
    Title,
    apply_structure,
)

REF = "struttura: articoli"
"""The reference every level rule of these tests comes from."""

PDF = "PDF p. 12"
"""The reference every correction of these tests comes from."""

DECISIONE = "decisione 01/12/2026: titolo"
"""The reference every title of these tests comes from."""

DOCUMENT = (
    "---\n"
    "titolo: Art. 10\n"
    "---\n"
    "\n"
    "# Titolo\n"
    "\n"
    "Art. 10\n"
    "\n"
    "## Art. 10\n"
    "\n"
    "Art. 10\n"
    "secondo rigo del paragrafo.\n"
    "\n"
    "```\n"
    "Art. 10\n"
    "```\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| Art. 10 | x |\n"
)
"""A document with one line for every case: line 7 is a paragraph of a single line, line 9 a
heading, line 11 the first line of a paragraph of two, lines 14 to 16 a fenced code block, lines
18 to 20 a table and lines 1 to 3 the front matter."""

DOCUMENT_MATCHED = (
    "---\n"
    "titolo: Art. 10\n"
    "---\n"
    "\n"
    "# Titolo\n"
    "\n"
    "### Art. 10\n"
    "\n"
    "### Art. 10\n"
    "\n"
    "Art. 10\n"
    "secondo rigo del paragrafo.\n"
    "\n"
    "```\n"
    "Art. 10\n"
    "```\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| Art. 10 | x |\n"
)
"""`DOCUMENT` with the two lines the pattern reaches made headings of level 3."""

DOCUMENT_PARAGRAPH = (
    "---\n"
    "titolo: Art. 10\n"
    "---\n"
    "\n"
    "# Titolo\n"
    "\n"
    "Art. 10\n"
    "\n"
    "Art. 10\n"
    "\n"
    "Art. 10\n"
    "secondo rigo del paragrafo.\n"
    "\n"
    "```\n"
    "Art. 10\n"
    "```\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| Art. 10 | x |\n"
)
"""`DOCUMENT` with the heading of line 9 given back as a paragraph."""

DOCUMENT_LEVEL_FOUR = (
    "---\n"
    "titolo: Art. 10\n"
    "---\n"
    "\n"
    "# Titolo\n"
    "\n"
    "Art. 10\n"
    "\n"
    "#### Art. 10\n"
    "\n"
    "Art. 10\n"
    "secondo rigo del paragrafo.\n"
    "\n"
    "```\n"
    "Art. 10\n"
    "```\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| Art. 10 | x |\n"
)
"""`DOCUMENT` with the heading of line 9 brought to level 4."""

DOCUMENT_LEVEL_FIVE = (
    "---\n"
    "titolo: Art. 10\n"
    "---\n"
    "\n"
    "# Titolo\n"
    "\n"
    "Art. 10\n"
    "\n"
    "##### Art. 10\n"
    "\n"
    "Art. 10\n"
    "secondo rigo del paragrafo.\n"
    "\n"
    "```\n"
    "Art. 10\n"
    "```\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| Art. 10 | x |\n"
)
"""`DOCUMENT` with the heading of line 9 brought to level 5."""

CORRECTED = (
    "# Titolo\n"
    "\n"
    "Testo con l0 kW in linea.\n"
    "\n"
    "Testo con l0 kW e l0 kW qui.\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| l0 kW | x |\n"
)
"""A document with the text to correct written once on line 3, twice on line 5 and once inside the
table on line 9."""

CORRECTED_LINE_3 = (
    "# Titolo\n"
    "\n"
    "Testo con 10 kW in linea.\n"
    "\n"
    "Testo con l0 kW e l0 kW qui.\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| l0 kW | x |\n"
)
"""`CORRECTED` with the line the correction of line 3 gives back."""

CORRECTED_LINE_9 = (
    "# Titolo\n"
    "\n"
    "Testo con l0 kW in linea.\n"
    "\n"
    "Testo con l0 kW e l0 kW qui.\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| 10 kW | x |\n"
)
"""`CORRECTED` with the line of the table the correction gives back."""

CRLF_DOCUMENT = "# Titolo\r\n\r\nTesto con l0 kW in linea.\r\n"
"""A document written with the Windows line endings."""

CRLF_CORRECTED = "# Titolo\r\n\r\nTesto con 10 kW in linea.\r\n"
"""`CRLF_DOCUMENT` with the corrected line and the line endings it came with."""

CRLF_TITLE = "# Decreto\r\n\r\n# Titolo\r\n\r\nTesto con l0 kW in linea.\r\n"
"""`CRLF_DOCUMENT` with the title added at the top, with the line endings of the document."""

TITLE_DOCUMENT = (
    "---\ntitolo: Guida\n---\n\nDECRETO LEGISLATIVO 25 NOVEMBRE 2024\n\nArt. 1\n\nTesto.\n"
)
"""A document with a front matter, the line on line 5 that becomes its title and one on line 7."""

TITLE_PROMOTED = (
    "---\ntitolo: Guida\n---\n\n# DECRETO LEGISLATIVO 25 NOVEMBRE 2024\n\nArt. 1\n\nTesto.\n"
)
"""`TITLE_DOCUMENT` with the title written where the line of the title already is."""

TITLE_ADDED = (
    "---\n"
    "titolo: Guida\n"
    "---\n"
    "# Decreto legge 190/2024\n"
    "\n"
    "\n"
    "DECRETO LEGISLATIVO 25 NOVEMBRE 2024\n"
    "\n"
    "### Art. 1\n"
    "\n"
    "Testo.\n"
)
"""`TITLE_DOCUMENT` with the title added after the front matter and line 7 made a heading: the line
the title was taken from stays where it is, the title is written above it."""


def structure(
    levels: list[LevelRule] | None = None,
    corrections: list[Correction] | None = None,
    title: Title | None = None,
) -> Structure:
    """The rules of one document, as the tests write them."""
    return Structure(list(levels or []), list(corrections or []), title)


def test_empty_structure_gives_the_text_back():
    assert apply_structure(DOCUMENT, None) == StructureResult(DOCUMENT, [], [])
    assert apply_structure(DOCUMENT, EMPTY) == StructureResult(DOCUMENT, [], [])


def test_match_rule_changes_every_line_it_matches():
    rule = LevelRule(REF, 3, None, None, r"Art\. \d+")

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT_MATCHED
    assert result.changes == [
        StructureChange(LEVEL, 7, "Art. 10", "### Art. 10", REF),
        StructureChange(LEVEL, 9, "## Art. 10", "### Art. 10", REF),
    ]
    assert result.unmatched == []


def test_the_pattern_is_matched_on_the_text_as_it_is_written():
    rule = LevelRule(REF, 3, None, None, "ART\\. \\d+")

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT
    assert result.changes == []
    assert result.unmatched == [rule]


def test_a_heading_line_becomes_a_paragraph():
    rule = LevelRule(REF, 0, 9, "Art. 10", None)

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT_PARAGRAPH
    assert result.changes == [StructureChange(LEVEL, 9, "## Art. 10", "Art. 10", REF)]
    assert result.unmatched == []


def test_a_paragraph_line_becomes_a_heading():
    rule = LevelRule(REF, 3, 7, "Art. 10", None)

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT.replace(
        "Art. 10\n\n## Art. 10\n", "### Art. 10\n\n## Art. 10\n", 1
    )
    assert result.changes == [StructureChange(LEVEL, 7, "Art. 10", "### Art. 10", REF)]
    assert result.unmatched == []


def test_a_rule_on_a_line_of_a_paragraph_of_two_lines_matches_nothing():
    rule = LevelRule(REF, 3, 11, "Art. 10", None)

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT
    assert result.changes == []
    assert result.unmatched == [rule]


def test_the_guard_of_a_line_is_compared_collapsed_and_casefolded():
    rule = LevelRule(REF, 4, 9, "  art.   10  ", None)

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT_LEVEL_FOUR
    assert result.changes == [StructureChange(LEVEL, 9, "## Art. 10", "#### Art. 10", REF)]
    assert result.unmatched == []


def test_a_rule_that_changes_nothing_on_the_line_it_matched_is_not_unmatched():
    rule = LevelRule(REF, 2, 9, "Art. 10", None)

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT
    assert result.changes == []
    assert result.unmatched == []


def test_a_rule_whose_guard_does_not_match_changes_nothing():
    rule = LevelRule(REF, 3, 7, "Art. 11", None)

    result = apply_structure(DOCUMENT, structure(levels=[rule]))

    assert result.text == DOCUMENT
    assert result.changes == []
    assert result.unmatched == [rule]


def test_the_last_rule_wins_on_a_line_two_of_them_match():
    rules = [
        LevelRule("il primo", 4, 9, "Art. 10", None),
        LevelRule("il secondo", 5, 9, "Art. 10", None),
    ]

    result = apply_structure(DOCUMENT, structure(levels=rules))

    assert result.text == DOCUMENT_LEVEL_FIVE
    assert result.changes == [
        StructureChange(LEVEL, 9, "## Art. 10", "##### Art. 10", "il secondo")
    ]
    assert result.unmatched == []


def test_the_rule_that_matches_wins_when_the_other_does_not():
    rules = [LevelRule("il primo", 4, 9, "Art. 10", None), LevelRule("il secondo", 5, 9, "x", None)]

    result = apply_structure(DOCUMENT, structure(levels=rules))

    assert result.text == DOCUMENT.replace("## Art. 10\n", "#### Art. 10\n")
    assert result.changes == [StructureChange(LEVEL, 9, "## Art. 10", "#### Art. 10", "il primo")]
    assert result.unmatched == [rules[1]]


def test_a_correction_replaces_the_text_it_finds_once():
    rule = Correction(PDF, 3, "l0 kW", "10 kW")

    result = apply_structure(CORRECTED, structure(corrections=[rule]))

    assert result.text == CORRECTED_LINE_3
    assert result.changes == [
        StructureChange(
            CORRECTION, 3, "Testo con l0 kW in linea.", "Testo con 10 kW in linea.", PDF
        )
    ]
    assert result.unmatched == []


def test_a_correction_found_twice_on_the_line_matches_nothing():
    rule = Correction(PDF, 5, "l0 kW", "10 kW")

    result = apply_structure(CORRECTED, structure(corrections=[rule]))

    assert result.text == CORRECTED
    assert result.changes == []
    assert result.unmatched == [rule]


def test_a_correction_not_found_on_the_line_matches_nothing():
    rule = Correction(PDF, 3, "l1 kW", "10 kW")

    result = apply_structure(CORRECTED, structure(corrections=[rule]))

    assert result.text == CORRECTED
    assert result.changes == []
    assert result.unmatched == [rule]


def test_a_correction_on_a_line_that_is_not_there_matches_nothing():
    rule = Correction(PDF, 99, "l0 kW", "10 kW")

    result = apply_structure(CORRECTED, structure(corrections=[rule]))

    assert result.text == CORRECTED
    assert result.changes == []
    assert result.unmatched == [rule]


def test_a_correction_is_applied_inside_a_table():
    rule = Correction(PDF, 9, "l0 kW", "10 kW")

    result = apply_structure(CORRECTED, structure(corrections=[rule]))

    assert result.text == CORRECTED_LINE_9
    assert result.changes == [StructureChange(CORRECTION, 9, "| l0 kW | x |", "| 10 kW | x |", PDF)]


def test_a_correction_and_a_level_rule_work_on_the_same_line():
    result = apply_structure(
        DOCUMENT,
        structure(
            levels=[LevelRule(REF, 3, 9, "Art. 10", None)],
            corrections=[Correction(PDF, 9, "Art. 10", "Art. 11")],
        ),
    )

    assert result.text == DOCUMENT.replace("## Art. 10\n", "### Art. 11\n")
    assert result.changes == [
        StructureChange(CORRECTION, 9, "## Art. 10", "## Art. 11", PDF),
        StructureChange(LEVEL, 9, "## Art. 11", "### Art. 11", REF),
    ]
    assert result.unmatched == []


def test_the_title_promotes_the_line_it_names():
    title = Title(DECISIONE, 5, "DECRETO LEGISLATIVO 25 NOVEMBRE 2024", None)

    result = apply_structure(TITLE_DOCUMENT, structure(title=title))

    assert result.text == TITLE_PROMOTED
    assert result.changes == [
        StructureChange(
            TITLE,
            5,
            "DECRETO LEGISLATIVO 25 NOVEMBRE 2024",
            "# DECRETO LEGISLATIVO 25 NOVEMBRE 2024",
            DECISIONE,
        )
    ]
    assert result.unmatched == []


def test_the_title_is_added_after_the_front_matter_and_the_other_rules_keep_their_lines():
    title = Title(DECISIONE, None, None, "Decreto legge 190/2024")
    rule = LevelRule(REF, 3, 7, "Art. 1", None)

    result = apply_structure(TITLE_DOCUMENT, structure(levels=[rule], title=title))

    assert result.text == TITLE_ADDED
    assert result.changes == [
        StructureChange(TITLE, 4, "", "# Decreto legge 190/2024", DECISIONE),
        StructureChange(LEVEL, 7, "Art. 1", "### Art. 1", REF),
    ]
    assert result.unmatched == []


def test_an_added_title_uses_the_line_ending_of_the_document():
    result = apply_structure(
        CRLF_DOCUMENT, structure(title=Title(DECISIONE, None, None, "Decreto"))
    )

    assert result.text == CRLF_TITLE
    assert result.changes == [StructureChange(TITLE, 1, "", "# Decreto", DECISIONE)]


def test_a_title_whose_guard_does_not_match_changes_nothing():
    title = Title(DECISIONE, 5, "Decreto legge 190/2024", None)

    result = apply_structure(TITLE_DOCUMENT, structure(title=title))

    assert result.text == TITLE_DOCUMENT
    assert result.changes == []
    assert result.unmatched == [title]


CORRECTED_COUNTS = (
    "# Titolo\n"
    "\n"
    "Testo con l0 kW in linea.\n"
    "\n"
    "Testo con l0 kW e l0 kW qui.\n"
    "\n"
    "Testo con l0 kW, l0 kW e ancora l0 kW.\n"
)
"""A document with the text to correct written once on line 3, twice on line 5 and three times on
line 7."""

CORRECTED_TWICE = (
    "# Titolo\n"
    "\n"
    "Testo con l0 kW in linea.\n"
    "\n"
    "Testo con 10 kW e 10 kW qui.\n"
    "\n"
    "Testo con l0 kW, l0 kW e ancora l0 kW.\n"
)
"""`CORRECTED_COUNTS` with both the occurrences the rule of line 5 counts corrected."""

CORRECTED_THRICE = (
    "# Titolo\n"
    "\n"
    "Testo con l0 kW in linea.\n"
    "\n"
    "Testo con l0 kW e l0 kW qui.\n"
    "\n"
    "Testo con 10 kW, 10 kW e ancora 10 kW.\n"
)
"""`CORRECTED_COUNTS` with all the three occurrences the rule of line 7 counts corrected."""


def test_a_correction_replaces_every_occurrence_it_counts():
    rule = Correction(PDF, 5, "l0 kW", "10 kW", 2)

    result = apply_structure(CORRECTED_COUNTS, structure(corrections=[rule]))

    assert result.text == CORRECTED_TWICE
    assert result.changes == [
        StructureChange(
            CORRECTION, 5, "Testo con l0 kW e l0 kW qui.", "Testo con 10 kW e 10 kW qui.", PDF
        )
    ]
    assert result.unmatched == []


def test_a_correction_that_counts_three_replaces_all_three_occurrences():
    rule = Correction(PDF, 7, "l0 kW", "10 kW", 3)

    result = apply_structure(CORRECTED_COUNTS, structure(corrections=[rule]))

    assert result.text == CORRECTED_THRICE
    assert result.changes == [
        StructureChange(
            CORRECTION,
            7,
            "Testo con l0 kW, l0 kW e ancora l0 kW.",
            "Testo con 10 kW, 10 kW e ancora 10 kW.",
            PDF,
        )
    ]
    assert result.unmatched == []


def test_a_correction_that_counts_one_occurrence_more_than_it_finds_matches_nothing():
    rule = Correction(PDF, 3, "l0 kW", "10 kW", 2)

    result = apply_structure(CORRECTED_COUNTS, structure(corrections=[rule]))

    assert result.text == CORRECTED_COUNTS
    assert result.changes == []
    assert result.unmatched == [rule]


def test_a_correction_that_counts_one_occurrence_less_than_it_finds_matches_nothing():
    rule = Correction(PDF, 7, "l0 kW", "10 kW", 2)

    result = apply_structure(CORRECTED_COUNTS, structure(corrections=[rule]))

    assert result.text == CORRECTED_COUNTS
    assert result.changes == []
    assert result.unmatched == [rule]


def structure_with(
    rewrites: list[Rewrite],
    levels: list[LevelRule] | None = None,
    corrections: list[Correction] | None = None,
) -> Structure:
    """The rules of one document with the rewrites, as the tests write them."""
    return Structure(list(levels or []), list(corrections or []), None, list(rewrites))


REWRITE_DOCUMENT = (
    "# Glossario\n"
    "\n"
    "| Termine | Definizione |\n"
    "| --- | --- |\n"
    "| FV Fotovoltaico | Impianto a fonte solare l0 kW. |\n"
    "\n"
    "Art. 10\n"
    "\n"
    "Rigo da riscrivere con l0 kW.\n"
    "\n"
    "Ultimo rigo.\n"
)
"""A document with the table of lines 3 to 5 to rewrite, a paragraph the rules still reach on
line 7, one on line 9 that a rewrite takes and one on line 11."""

REWRITE_TABLE = "## Termine\n\n### Definizione\n"
"""The header row of the table written back as the two headings it stands for."""

REWRITE_BLOCK = "## FV Fotovoltaico\n\nImpianto a fonte solare 10 kW.\n"
"""The whole table written back as a heading and a paragraph, the word the OCR read wrong fixed."""

REWRITE_ROWS = (
    "| Termine | Definizione |\n"
    "| --- | --- |\n"
    "| FV Fotovoltaico | Impianto a fonte solare l0 kW. |\n"
)
"""Lines 3 to 5 of `REWRITE_DOCUMENT`, the words of the table as they are written."""

REWRITE_DOCUMENT_TABLE = (
    "# Glossario\n"
    "\n"
    "## Termine\n"
    "\n"
    "### Definizione\n"
    "| --- | --- |\n"
    "| FV Fotovoltaico | Impianto a fonte solare l0 kW. |\n"
    "\n"
    "Art. 10\n"
    "\n"
    "Rigo da riscrivere con l0 kW.\n"
    "\n"
    "Ultimo rigo.\n"
)
"""`REWRITE_DOCUMENT` with line 3 written back as the two headings, nothing else changed."""

REWRITE_DOCUMENT_BLOCK = (
    "# Glossario\n"
    "\n"
    "## FV Fotovoltaico\n"
    "\n"
    "Impianto a fonte solare 10 kW.\n"
    "\n"
    "Art. 10\n"
    "\n"
    "Rigo da riscrivere con l0 kW.\n"
    "\n"
    "Ultimo rigo.\n"
)
"""`REWRITE_DOCUMENT` with the table written back as a heading and a paragraph."""

REWRITE_DOCUMENT_LEVEL = (
    "# Glossario\n"
    "\n"
    "## Termine\n"
    "\n"
    "### Definizione\n"
    "| --- | --- |\n"
    "| FV Fotovoltaico | Impianto a fonte solare l0 kW. |\n"
    "\n"
    "### Art. 10\n"
    "\n"
    "Rigo da riscrivere con l0 kW.\n"
    "\n"
    "Ultimo rigo.\n"
)
"""`REWRITE_DOCUMENT_TABLE` with the paragraph the rewrite left on line 7 made a heading."""

REWRITE_DOCUMENT_LINE_9 = REWRITE_DOCUMENT.replace("Rigo da riscrivere con l0 kW.", "## Rigo")
"""`REWRITE_DOCUMENT` with the line 9 written back as a heading of its own."""

CRLF_REWRITE_DOCUMENT = "# Titolo\r\n\r\nTesto con l0 kW in linea.\r\n\r\nUltimo rigo.\r\n"
"""A document written with the Windows line endings, with the line 3 to rewrite."""

CRLF_REWRITTEN = "# Titolo\r\n\r\n## Testo con 10 kW in linea.\r\n\r\nUltimo rigo.\r\n"
"""`CRLF_REWRITE_DOCUMENT` with line 3 rewritten, the line endings it came with kept."""

HEADER_OUT = Difference(PDF, "Termine Definizione", "")
"""The words of the header row a rewrite of the whole table does not have."""

WORD_CORRECTED = Difference(PDF, "l0", "10")
"""The word the OCR read wrong on the last line of the table."""


def test_a_rewrite_whose_words_are_the_ones_of_the_block_applies():
    rule = Rewrite(REF, 3, 3, REWRITE_TABLE, ())

    result = apply_structure(REWRITE_DOCUMENT, structure_with([rule]))

    assert result.text == REWRITE_DOCUMENT_TABLE
    assert result.changes == [StructureChange(REWRITE, 3, "righe 3-3", "3 righe", REF)]
    assert result.unmatched == []


def test_a_rewrite_with_every_difference_it_has_listed_applies():
    rule = Rewrite(REF, 3, 5, REWRITE_BLOCK, (HEADER_OUT, WORD_CORRECTED))

    result = apply_structure(REWRITE_DOCUMENT, structure_with([rule]))

    assert result.text == REWRITE_DOCUMENT_BLOCK
    assert result.changes == [StructureChange(REWRITE, 3, "righe 3-5", "3 righe", REF)]
    assert result.unmatched == []


def test_a_rewrite_with_a_difference_it_has_not_listed_changes_nothing():
    rule = Rewrite(REF, 3, 5, REWRITE_BLOCK, (WORD_CORRECTED,))

    result = apply_structure(REWRITE_DOCUMENT, structure_with([rule]))

    assert result.text == REWRITE_DOCUMENT
    assert result.changes == []
    assert result.unmatched == [rule]


def test_a_rewrite_with_a_listed_difference_it_never_uses_changes_nothing():
    rule = Rewrite(REF, 3, 5, REWRITE_ROWS, (WORD_CORRECTED,))

    result = apply_structure(REWRITE_DOCUMENT, structure_with([rule]))

    assert result.text == REWRITE_DOCUMENT
    assert result.changes == []
    assert result.unmatched == [rule]


def test_a_rewrite_checks_the_words_the_corrections_corrected():
    rule = Rewrite(REF, 3, 5, REWRITE_BLOCK, (HEADER_OUT,))
    correction = Correction(PDF, 5, "l0 kW", "10 kW")

    result = apply_structure(REWRITE_DOCUMENT, structure_with([rule], corrections=[correction]))

    assert result.text == REWRITE_DOCUMENT_BLOCK
    assert result.changes == [
        StructureChange(REWRITE, 3, "righe 3-5", "3 righe", REF),
        StructureChange(
            CORRECTION,
            5,
            "| FV Fotovoltaico | Impianto a fonte solare l0 kW. |",
            "| FV Fotovoltaico | Impianto a fonte solare 10 kW. |",
            PDF,
        ),
    ]
    assert result.unmatched == []


def test_the_second_of_two_rewrites_on_the_same_lines_matches_nothing():
    first = Rewrite(REF, 3, 5, REWRITE_BLOCK, (HEADER_OUT, WORD_CORRECTED))
    second = Rewrite(REF, 5, 7, REWRITE_ROWS, ())

    result = apply_structure(REWRITE_DOCUMENT, structure_with([first, second]))

    assert result.text == REWRITE_DOCUMENT_BLOCK
    assert result.changes == [StructureChange(REWRITE, 3, "righe 3-5", "3 righe", REF)]
    assert result.unmatched == [second]


def test_a_level_rule_after_a_rewrite_keeps_the_line_number_of_the_document():
    rule = Rewrite(REF, 3, 3, REWRITE_TABLE, ())
    level = LevelRule(REF, 3, 7, "Art. 10", None)

    result = apply_structure(REWRITE_DOCUMENT, structure_with([rule], levels=[level]))

    assert result.text == REWRITE_DOCUMENT_LEVEL
    assert result.changes == [
        StructureChange(REWRITE, 3, "righe 3-3", "3 righe", REF),
        StructureChange(LEVEL, 7, "Art. 10", "### Art. 10", REF),
    ]
    assert result.unmatched == []


def test_a_level_rule_on_a_line_a_rewrite_took_matches_nothing():
    rule = Rewrite(REF, 9, 9, "## Rigo\n", (Difference(PDF, "da riscrivere con l0 kW.", ""),))
    level = LevelRule(REF, 3, 9, "Rigo da riscrivere con l0 kW.", None)

    result = apply_structure(REWRITE_DOCUMENT, structure_with([rule], levels=[level]))

    assert result.text == REWRITE_DOCUMENT_LINE_9
    assert result.changes == [StructureChange(REWRITE, 9, "righe 9-9", "1 righe", REF)]
    assert result.unmatched == [level]


def test_a_rewrite_uses_the_line_ending_of_the_document():
    rule = Rewrite(PDF, 3, 3, "## Testo con 10 kW in linea.\n", (WORD_CORRECTED,))

    result = apply_structure(CRLF_REWRITE_DOCUMENT, structure_with([rule]))

    assert result.text == CRLF_REWRITTEN
    assert result.changes == [StructureChange(REWRITE, 3, "righe 3-3", "1 righe", PDF)]
    assert result.unmatched == []

"""The normalization of the OCR artefacts of the knowledge base documents.

Every rule is checked on its own with the exact text it gives and the exact list of changes it
logs, and one document mixes them all: what is not an artefact stays byte for byte as it is.
"""

from services.assistant.kb.normalization import normalize
from services.assistant.kb.validation import LONG_HEADING_CHARS

DOC = "07_doc"
"""The document the tests normalize: the image rule writes the paths of its images folder."""

LONG_HEADING = (
    "Il cittadino può richiedere il contributo per l'impianto fotovoltaico sul tetto." * 3
)
"""A heading longer than `LONG_HEADING_CHARS`, built from the sentence of the validation tests."""

MIXED = (
    "# Titolo\n"
    "\n"
    "## 《\n"
    "\n"
    f"## {LONG_HEADING}\n"
    "\n"
    "Testo con $ \\underline{\\text{paragrafo 1.1}} $ in linea.\n"
    "\n"
    '<table border="1" style="margin: auto;">\n'
    "<tr><td>a</td><td style='x'>b</td></tr>\n"
    "</table>\n"
    "\n"
    "![figura](./imgs/07_doc/x.jpg)\n"
)
"""A document that triggers every rule, at least one change each."""

MIXED_NORMALIZED = (
    "# Titolo\n"
    "\n"
    "《\n"
    "\n"
    f"{LONG_HEADING}\n"
    "\n"
    "Testo con  paragrafo 1.1  in linea.\n"
    "\n"
    "<table>\n"
    "<tr><td>a</td><td>b</td></tr>\n"
    "</table>\n"
    "\n"
    "![figura](imgs/07_doc/x.jpg)\n"
)
"""What `MIXED` becomes once every rule has done its part."""

MIXED_CHANGES = [
    ("EMPTY_HEADING_TO_PARAGRAPH", 3, "## 《", "《"),
    ("LONG_HEADING_TO_PARAGRAPH", 5, f"## {LONG_HEADING}", LONG_HEADING),
    ("LATEX_TEXT", 7, "$ \\underline{\\text{paragrafo 1.1}} $", " paragrafo 1.1 "),
    ("TABLE_STYLE", 9, '<table border="1" style="margin: auto;">', "<table>"),
    ("TABLE_STYLE", 10, "<td style='x'>", "<td>"),
    ("IMAGE_PATH", 13, "./imgs/07_doc/x.jpg", "imgs/07_doc/x.jpg"),
]
"""The changes `MIXED` logs, in the order they are written in the document."""


def test_normalize_empty_heading_becomes_paragraph():
    text = "# Titolo\n\n## 《\n\nTesto.\n\n#####\n\nAltro testo.\n"

    result, changes = normalize(text, DOC)

    assert result == "# Titolo\n\n《\n\nTesto.\n\n\n\nAltro testo.\n"
    assert [(c.rule, c.line, c.before, c.after) for c in changes] == [
        ("EMPTY_HEADING_TO_PARAGRAPH", 3, "## 《", "《"),
        ("EMPTY_HEADING_TO_PARAGRAPH", 7, "#####", ""),
    ]


def test_normalize_long_heading_becomes_paragraph():
    assert len(LONG_HEADING) > LONG_HEADING_CHARS

    text = f"# Titolo\n\n## {LONG_HEADING}\n\nTesto.\n"

    result, changes = normalize(text, DOC)

    assert result == f"# Titolo\n\n{LONG_HEADING}\n\nTesto.\n"
    assert [(c.rule, c.line, c.before, c.after) for c in changes] == [
        ("LONG_HEADING_TO_PARAGRAPH", 3, f"## {LONG_HEADING}", LONG_HEADING)
    ]


def test_normalize_latex_text_is_unwrapped():
    text = (
        "Testo con $ \\underline{\\text{paragrafo 1.1}} $ in linea.\n"
        "\n"
        "Testo con $P_{cc} = \\text{quota residua}$ in linea.\n"
    )

    result, changes = normalize(text, DOC)

    assert result == (
        "Testo con  paragrafo 1.1  in linea.\n\nTesto con $P_{cc} = quota residua$ in linea.\n"
    )
    assert [(c.rule, c.line, c.before, c.after) for c in changes] == [
        ("LATEX_TEXT", 1, "$ \\underline{\\text{paragrafo 1.1}} $", " paragrafo 1.1 "),
        ("LATEX_TEXT", 3, "\\text{quota residua}", "quota residua"),
    ]


def test_normalize_removes_table_style_and_border():
    text = (
        '<table border="1" style="margin: auto;">\n'
        "\n"
        "<tr><TD style='x'>a</TD></tr>\n"
        "\n"
        '<table border=1><td colspan="2">b</td></table>\n'
    )

    result, changes = normalize(text, DOC)

    assert result == '<table>\n\n<tr><TD>a</TD></tr>\n\n<table><td colspan="2">b</td></table>\n'
    assert [(c.rule, c.line, c.before, c.after) for c in changes] == [
        ("TABLE_STYLE", 1, '<table border="1" style="margin: auto;">', "<table>"),
        ("TABLE_STYLE", 3, "<TD style='x'>", "<TD>"),
        ("TABLE_STYLE", 5, "<table border=1>", "<table>"),
    ]


def test_normalize_rewrites_image_paths_to_imgs_folder():
    text = (
        "![figura](./imgs/07_doc/x.jpg)\n"
        "\n"
        '<img src="imgs\\07_doc\\y.jpg" alt="y">\n'
        "\n"
        "![z](C:\\Users\\me\\imgs\\07_doc\\z.jpg)\n"
        "\n"
        "![ok](imgs/07_doc/w.jpg)\n"
        "\n"
        "![remota](https://example.com/x.jpg)\n"
    )

    result, changes = normalize(text, DOC)

    assert result == (
        "![figura](imgs/07_doc/x.jpg)\n"
        "\n"
        '<img src="imgs/07_doc/y.jpg" alt="y">\n'
        "\n"
        "![z](imgs/07_doc/z.jpg)\n"
        "\n"
        "![ok](imgs/07_doc/w.jpg)\n"
        "\n"
        "![remota](https://example.com/x.jpg)\n"
    )
    assert [(c.rule, c.line, c.before, c.after) for c in changes] == [
        ("IMAGE_PATH", 1, "./imgs/07_doc/x.jpg", "imgs/07_doc/x.jpg"),
        ("IMAGE_PATH", 3, "imgs\\07_doc\\y.jpg", "imgs/07_doc/y.jpg"),
        ("IMAGE_PATH", 5, "C:\\Users\\me\\imgs\\07_doc\\z.jpg", "imgs/07_doc/z.jpg"),
    ]


def test_normalize_leaves_other_text_byte_identical():
    text = (
        "---\n"
        "titolo: Titolo\n"
        "---\n"
        "\r\n"
        "# Titolo\r\n"
        "\r\n"
        "Testo con ![figura](imgs/07_doc/x.jpg) in linea.\r\n"
        "\r\n"
        "```markdown\r\n"
        "# 《\r\n"
        "\\text{a}\r\n"
        '<td style="x">\r\n'
        "```\r\n"
        "\r\n"
        "| Colonna | Valore |\r\n"
        "| --- | --- |\r\n"
        "| riga | valore |\r\n"
        "\r\n"
        "<table>\r\n<tr><td>cella</td></tr>\r\n</table>\r\n"
    )

    result, changes = normalize(text, DOC)

    assert result == text
    assert changes == []


def test_normalize_is_idempotent():
    once, first = normalize(MIXED, DOC)
    twice, second = normalize(once, DOC)

    assert once == MIXED_NORMALIZED
    assert len(first) == len(MIXED_CHANGES)
    assert twice == once
    assert second == []


def test_normalize_logs_every_change():
    result, changes = normalize(MIXED, DOC)

    assert result == MIXED_NORMALIZED
    assert [(c.rule, c.line, c.before, c.after) for c in changes] == MIXED_CHANGES

r"""The section tree the documents are read as, before they are cut into chunks.

The tree is built by the parser of `validation`, never by a regular expression on the text: a `#`
inside a code block is not a heading, and the front matter is neither a heading nor part of the
body. A section runs from its heading to the next heading of the same or of a shallower level, the
deeper headings are its children, a skipped level stays under the parent the document was already
on, and the text before the first heading is a section of level 0. The tests are written on these
rules, on the blocks the parser sees, and on the documents of the knowledge base as they are.
"""

import re
from pathlib import Path

from services.assistant.kb.markdown_tree import (
    Block,
    DocumentTree,
    parse_document,
    strip_front_matter,
)

LINE_END = re.compile(r"\r\n|\r|\n")
"""The endings that end a line, the same the parser counts."""

FRONT_MATTER = "---\ntitolo: Titolo\n---\n"
"""The front matter of `DOCUMENT`, which is not part of its body."""

DOCUMENT = (
    FRONT_MATTER + "\n"
    "Testo prima del primo titolo.\n"
    "\n"
    "# **Art. 1**\n"
    "\n"
    "- lista uno\n"
    "- lista due\n"
    "\n"
    "![solo immagine](imgs/cane.png)\n"
    "\n"
    "Testo con ![un'immagine](imgs/cane.png) in linea.\n"
    "\n"
    "## Sotto\n"
    "\n"
    "| Colonna | Valore |\n"
    "| --- | --- |\n"
    "| riga | valore |\n"
    "\n"
    "### Sotto sotto\n"
    "\n"
    "> Una citazione.\n"
    "\n"
    "```python\n"
    "# non un titolo\n"
    "```\n"
    "\n"
    "## Altro\n"
    "\n"
    '<div style="text-align: center;"><img src="imgs/gatto.png" alt="Gatto" /></div>\n'
)
"""A document with one of everything: the front matter, a preamble, a list, a table, a quote, a
fence with a heading written inside it, an HTML table and an image standing alone."""

DOCUMENT_NO_PREAMBLE = (
    "# Titolo\n\nTesto sotto il titolo.\n\n## Sotto\n\nTesto della sottosezione.\n"
)
"""A document that opens with its heading: there is nothing before it to make a preamble."""

DOCUMENT_SKIPPED_LEVEL = "# Uno\n\nTesto.\n\n## Due\n\nTesto.\n\n#### Quattro\n\nTesto.\n"
"""A document that skips a level: the fourth one stays under the second, it does not stand alone."""

DOCUMENT_SIBLINGS = "# Uno\n\nTesto uno.\n\n## Due\n\nTesto due.\n\n### Tre\n\n# Quattro\n"
"""A document where a section ends where the next heading of its own level begins, and where the
last heading has no block of its own."""

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base" / "kb"
"""The folder of the knowledge base documents of the repository."""


def line_offsets(text: str) -> list[int]:
    """Where every line of `text` begins, counted the way the parser counts the lines."""
    offsets = [0]
    for match in LINE_END.finditer(text):
        offsets.append(match.end())
    return offsets


def blocks_of(tree: DocumentTree) -> list[Block]:
    """Every block of the tree, in the order the tree walks them."""
    return [block for section in tree.walk() for block in section.blocks]


def test_tree_preamble_is_level_zero():
    tree = parse_document(DOCUMENT)

    preamble, heading = tree.sections[0], tree.sections[1]
    assert preamble.level == 0
    assert preamble.heading == ""
    assert preamble.heading_path == []
    assert preamble.position == 0
    assert [block.kind for block in preamble.blocks] == ["paragraph"]
    assert preamble.span_start == 0
    assert preamble.span_end == preamble.blocks[0].span[1]
    assert heading.level == 1
    assert heading.position == 1


def test_tree_without_preamble_starts_with_first_heading():
    tree = parse_document(DOCUMENT_NO_PREAMBLE)

    assert tree.body == DOCUMENT_NO_PREAMBLE
    assert [section.level for section in tree.walk()] == [1, 2]
    assert tree.sections[0].position == 0
    assert tree.sections[0].heading == "Titolo"


def test_tree_section_ends_at_same_or_higher_level():
    tree = parse_document(DOCUMENT_SIBLINGS)

    uno, quattro = tree.sections
    due = uno.children[0]
    tre = due.children[0]
    assert [section.heading for section in tree.walk()] == ["Uno", "Due", "Tre", "Quattro"]
    assert due.span_end == due.blocks[0].span[1]
    assert uno.span_end == due.span_end
    assert tre.span_end == tree.body.index("### Tre\n") + len("### Tre\n")
    assert quattro.span_end == len(tree.body)


def test_tree_skipped_levels_keep_nesting():
    tree = parse_document(DOCUMENT_SKIPPED_LEVEL)

    uno = tree.sections[0]
    due = uno.children[0]
    quattro = due.children[0]
    assert [section.level for section in tree.walk()] == [1, 2, 4]
    assert quattro.heading_path == ["Uno", "Due", "Quattro"]
    assert [section.position for section in tree.walk()] == [0, 1, 2]


def test_tree_hash_in_code_fence_is_not_heading():
    tree = parse_document(DOCUMENT)

    fences = [block for block in blocks_of(tree) if block.kind == "code"]
    assert [section.heading for section in tree.walk()][1:] == [
        "**Art. 1**",
        "Sotto",
        "Sotto sotto",
        "Altro",
    ]
    assert len(fences) == 1
    assert fences[0].text.startswith("```python")
    assert "# non un titolo" in fences[0].text


def test_tree_html_table_is_one_block():
    tree = parse_document(
        "# Titolo\n\nTesto.\n\n<table>\n<tr><td>Colonna</td><td>Valore</td></tr>\n</table>\n"
    )

    assert [block.kind for block in blocks_of(tree)] == ["paragraph", "html_table"]
    assert blocks_of(tree)[1].text == (
        "<table>\n<tr><td>Colonna</td><td>Valore</td></tr>\n</table>\n"
    )


def test_tree_gfm_table_is_one_block():
    tree = parse_document(DOCUMENT)

    tables = [block for block in blocks_of(tree) if block.kind == "table"]
    assert len(tables) == 1
    assert tables[0].text == "| Colonna | Valore |\n| --- | --- |\n| riga | valore |\n"


def test_tree_image_block_is_recognised():
    tree = parse_document(DOCUMENT)

    images = [block for block in blocks_of(tree) if block.kind == "image"]
    assert len(images) == 2
    assert images[0].text == "![solo immagine](imgs/cane.png)\n"
    assert images[1].text.startswith("<div")
    assert [block.kind for block in blocks_of(tree) if block.kind == "paragraph"] == [
        "paragraph",
        "paragraph",
    ]


def test_tree_paragraph_with_text_and_image_is_a_paragraph():
    tree = parse_document("# Titolo\n\n![solo](imgs/cane.png)\n\nTesto ![cane](imgs/cane.png).\n")

    assert [block.kind for block in blocks_of(tree)] == ["image", "paragraph"]


def test_tree_thematic_break_is_not_a_block():
    tree = parse_document("# Titolo\n\nTesto.\n\n---\n\nAltro testo.\n")

    assert [block.kind for block in blocks_of(tree)] == ["paragraph", "paragraph"]


def test_tree_heading_path_is_complete():
    tree = parse_document(DOCUMENT)

    assert [section.heading_path for section in tree.walk()] == [
        [],
        ["**Art. 1**"],
        ["**Art. 1**", "Sotto"],
        ["**Art. 1**", "Sotto", "Sotto sotto"],
        ["**Art. 1**", "Altro"],
    ]


def test_tree_spans_point_to_source_text():
    tree = parse_document(DOCUMENT)

    for block in blocks_of(tree):
        start, end = block.span
        assert 0 <= start < end <= len(tree.body)
        assert tree.body[start:end] == block.text
    for section in tree.walk():
        if section.level and section.blocks:
            assert tree.body[section.span_start : section.span_end].startswith("#")


def test_tree_front_matter_is_excluded():
    tree = parse_document(DOCUMENT)

    assert strip_front_matter(DOCUMENT) == DOCUMENT[len(FRONT_MATTER) :]
    assert tree.body == strip_front_matter(DOCUMENT)
    assert "titolo: Titolo" not in tree.body
    assert [block.kind for block in tree.sections[0].blocks] == ["paragraph"]


def test_tree_walk_is_document_order():
    tree = parse_document(DOCUMENT)

    walked = list(tree.walk())
    assert [section.position for section in walked] == list(range(len(walked)))
    assert [section.heading for section in walked] == [
        "",
        "**Art. 1**",
        "Sotto",
        "Sotto sotto",
        "Altro",
    ]
    assert walked[1].children[0] is walked[2]
    assert walked[2].children[0] is walked[3]
    assert walked[1].children[1] is walked[4]


def test_tree_parses_every_knowledge_base_document():
    files = sorted(KNOWLEDGE_BASE.glob("*.md"))
    assert files

    for path in files:
        tree = parse_document(path.read_text(encoding="utf-8"))
        assert tree.sections, path.name
        blocks = blocks_of(tree)
        for block in blocks:
            start, end = block.span
            assert 0 <= start < end <= len(tree.body), (path.name, block)
            assert tree.body[start:end] == block.text, (path.name, block)
        offsets = line_offsets(tree.body)
        spans = [block.span for block in blocks]
        for line, offset in zip(LINE_END.split(tree.body), offsets, strict=True):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            assert any(start <= offset < end for start, end in spans), (path.name, line)

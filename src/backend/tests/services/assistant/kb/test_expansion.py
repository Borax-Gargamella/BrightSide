r"""Widen a retrieved window to the whole Markdown blocks it touches, the evidence of B0.

The document written in `tmp_path` has a heading, a paragraph of three sentences, a list of three
items, a table of two rows and another paragraph; the windows are cut at offsets found with `index`
on the body of the tree, the same body the expander reads back from the file. The last test runs on
the whole knowledge base with the real counter, and it is the slow one of the file.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from services.assistant.kb import expansion
from services.assistant.kb.baseline import baseline_windows
from services.assistant.kb.expansion import BlockExpander, ExpandedText
from services.assistant.kb.markdown_tree import parse_document
from services.assistant.kb.validation import count_tokens

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base" / "kb"
"""The folder of the knowledge base documents of the repository."""

TITLE = "# Title"
"""The heading of the document, which is no block and is touched by no window."""

PARAGRAPH_ONE = (
    "The first sentence of the paragraph. The second one sits in the middle. "
    "And the third one closes it.\n"
)
"""The paragraph the window of the first test is cut inside."""

LIST = "- first item of the list\n- second item of the list\n- third item of the list\n"
"""The list the window of the second test is cut inside one item of."""

TABLE = "| name | value |\n| --- | --- |\n| alpha | one |\n| beta | two |\n"
"""The table the window of the third test is cut inside one cell of."""

PARAGRAPH_TWO = "The last paragraph of the document stands alone.\n"
"""The paragraph the window of the first test reaches at its end."""

DOCUMENT = "\n".join([TITLE, PARAGRAPH_ONE, LIST, TABLE, PARAGRAPH_TWO])
"""The whole document, the blocks one after the other with a blank line between them."""


@pytest.fixture
def document(tmp_path: Path) -> Path:
    """The document written into `tmp_path`, the one the expander reads back."""
    path = tmp_path / "document.md"
    path.write_text(DOCUMENT, encoding="utf-8")
    return path


@pytest.fixture
def body() -> str:
    """The body of the document, the text every offset of the test is counted on."""
    return parse_document(DOCUMENT).body


@pytest.fixture
def expander(tmp_path: Path) -> BlockExpander:
    """The expander reading the documents of `tmp_path`."""
    return BlockExpander(tmp_path)


def window(body: str, marker: str) -> tuple[int, int, str]:
    """The window cut on `marker`, where it begins, where it ends and the text it holds.

    Args:
        body: The body of the document.
        marker: The words the window is cut on, the middle of the block it should grow to.

    Returns:
        tuple[int, int, str]: Where the window begins, where it ends and its text.
    """
    start = body.index(marker)
    end = start + len(marker)
    return start, end, body[start:end]


def test_window_expands_to_whole_paragraphs(document: Path, body: str, expander: BlockExpander):
    start = body.index("sits in the middle")
    end = body.index("stands alone")

    expanded = expander.expand(document.name, "b0", start, end, body[start:end])

    assert expanded.drifted is False
    assert expanded.text.startswith(PARAGRAPH_ONE)
    assert expanded.text.endswith(PARAGRAPH_TWO)
    assert LIST in expanded.text
    assert TABLE in expanded.text


def test_window_expands_to_whole_table(document: Path, body: str, expander: BlockExpander):
    start, end, text = window(body, "alpha")

    expanded = expander.expand(document.name, "b0", start, end, text)

    assert expanded.drifted is False
    assert expanded.text == TABLE


def test_window_expands_to_whole_list_item(document: Path, body: str, expander: BlockExpander):
    start, end, text = window(body, "second item")

    expanded = expander.expand(document.name, "b0", start, end, text)

    assert expanded.drifted is False
    assert expanded.text.startswith(LIST)
    assert expanded.text.rstrip("\n") == LIST.rstrip("\n")


def test_window_touching_no_block_stays_as_it_is(
    document: Path, body: str, expander: BlockExpander
):
    start, end, text = window(body, TITLE)

    expanded = expander.expand(document.name, "b0", start, end, text)

    assert expanded.drifted is False
    assert expanded.text == text


def test_window_opening_on_a_heading_keeps_the_heading(
    document: Path, body: str, expander: BlockExpander
):
    start = body.index(TITLE)
    end = body.index("The second one")

    expanded = expander.expand(document.name, "b0", start, end, body[start:end])

    assert expanded.drifted is False
    assert expanded.text == body[start : body.index(PARAGRAPH_ONE) + len(PARAGRAPH_ONE)]


def test_structured_chunk_is_unchanged(document: Path, expander: BlockExpander):
    chunk = "The second one sits in the middle.  And the third one\ncloses it."

    expanded = expander.expand(document.name, "structured", 0, 10, chunk)

    assert expanded == ExpandedText(chunk, False)


def test_structured_chunk_its_document_does_not_hold_drifts(
    document: Path, expander: BlockExpander
):
    glued = "And the third one closes it.- first item of the list"

    assert expander.expand(document.name, "structured", 0, 10, glued).drifted is True
    assert expander.expand("absent.md", "structured", 0, 10, "a stored chunk").drifted is True
    assert expander.is_faithful(document.name, "   ") is False


def test_changed_file_falls_back_to_stored_text(document: Path, body: str, expander: BlockExpander):
    start, end, _ = window(body, "sits in the middle")

    expanded = expander.expand(document.name, "b0", start, end, "another text entirely")

    assert expanded == ExpandedText("another text entirely", True)


def test_missing_file_falls_back_to_stored_text(expander: BlockExpander, body: str):
    expanded = expander.expand("absent.md", "b0", 0, len(body), body)

    assert expanded == ExpandedText(body, True)


def test_file_is_parsed_once(
    document: Path, body: str, expander: BlockExpander, monkeypatch: pytest.MonkeyPatch
):
    calls: list[str] = []
    parsed = expansion.parse_document

    def counted(text: str) -> object:
        calls.append(text)
        return parsed(text)

    monkeypatch.setattr(expansion, "parse_document", counted)
    first = window(body, "second item")
    second = window(body, "beta")

    assert expander.expand(document.name, "b0", *first).text.startswith(LIST)
    assert expander.expand(document.name, "b0", *second).text == TABLE
    assert calls == [DOCUMENT]


def test_every_b0_window_of_the_real_kb_expands():
    expander = BlockExpander(KNOWLEDGE_BASE)
    counter: Callable[[str], int] = count_tokens
    windows = 0
    grown = 0

    for path in sorted(KNOWLEDGE_BASE.glob("*.md")):
        body = parse_document(path.read_text(encoding="utf-8")).body
        for entry in baseline_windows(body, counter):
            expanded = expander.expand(
                path.name, "b0", entry.span_start, entry.span_end, entry.text
            )
            windows += 1
            grown += len(expanded.text) - len(entry.text)
            assert expanded.drifted is False
            assert entry.text in expanded.text
            assert len(expanded.text) >= len(entry.text)

    assert windows > 0
    assert grown > 0

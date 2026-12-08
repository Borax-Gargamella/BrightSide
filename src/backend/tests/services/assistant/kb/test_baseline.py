r"""The fixed windows of the B0 baseline, the term of comparison of the evaluation.

The baseline does not look at the sections: it cuts the body of a document, the front matter taken
off and the headings left as they are written, into fixed windows of `WINDOW_TOKENS` tokens cut on
words; the window after closes before the word that would take it over and restarts from the last
words of it that together make `OVERLAP_TOKENS` tokens, never from where the window began. Nothing
is written on a window: its text is exactly the span of the body it was cut from. The unit tests
count words or characters, the last one counts the real tokens of a document of the knowledge base.
"""

import re
from pathlib import Path

from services.assistant.kb.baseline import (
    OVERLAP_TOKENS,
    WINDOW_TOKENS,
    BaselineWindow,
    baseline_windows,
)
from services.assistant.kb.markdown_tree import strip_front_matter
from services.assistant.kb.validation import count_tokens

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base" / "kb"
"""The folder of the knowledge base documents of the repository."""

DOCUMENT = "12_ENEA_Guida-rapida-Bonus-Casa-ott-2021.md"
"""A document of the knowledge base, the one the windows are counted on for real."""

WORD = re.compile(r"\S+")
"""A word of the body, what the coverage of the windows is checked on."""

BODY = "# Titolo\n\nTesto della prima finestra.\n\n## Sotto\n\nTesto della seconda.\n"
"""A body with two headings, the headings left exactly as they are written."""


def count_words(text: str) -> int:
    """The words of `text`, standing in for the real counter in the unit tests."""
    return len(text.split())


def count_chars(text: str) -> int:
    """The characters of `text`, a counter where one word can be longer than a whole window."""
    return len(text)


def words(count: int) -> str:
    """A body of `count` words, each one numbered so a window can be recognised by it."""
    return " ".join(f"w{i:03d}" for i in range(count))


def starts(windows: list[BaselineWindow]) -> list[str]:
    """The first word of every window, which is where the window was restarted."""
    return [window.text.split()[0] for window in windows]


def uncovered(body: str, windows: list[BaselineWindow]) -> list[str]:
    """The words of `body` that no window covers."""
    spans = [(window.span_start, window.span_end) for window in windows]
    return [
        match.group()
        for match in WORD.finditer(body)
        if not any(start <= match.start() and match.end() <= end for start, end in spans)
    ]


def test_baseline_window_size_and_overlap():
    body = words(600)

    windows = baseline_windows(body, count_words)

    assert [count_words(window.text) for window in windows] == [256, 256, 152]
    assert starts(windows) == ["w000", "w224", "w448"]
    assert [window.position for window in windows] == [0, 1, 2]
    assert [window.token_count for window in windows] == [256, 256, 152]
    for before, after in zip(windows, windows[1:], strict=False):
        assert after.text.split()[:OVERLAP_TOKENS] == before.text.split()[-OVERLAP_TOKENS:]


def test_baseline_has_no_prefix():
    windows = baseline_windows(BODY, count_words)

    assert [window.text for window in windows] == [BODY.strip()]
    assert "Documento:" not in windows[0].text
    assert "Sezione:" not in windows[0].text


def test_baseline_text_matches_span():
    body = words(600)

    windows = baseline_windows(body, count_words)

    assert all(window.text == body[window.span_start : window.span_end] for window in windows)
    assert all(window.text == window.text.rstrip() for window in windows)
    assert all(window.span_end > window.span_start for window in windows)
    for before, after in zip(windows, windows[1:], strict=False):
        assert before.span_start < after.span_start < before.span_end


def test_baseline_long_word_makes_progress():
    long_word = "x" * 400
    body = f"parola {long_word} altra\n"

    windows = baseline_windows(body, count_chars)

    assert [window.text for window in windows] == ["parola", long_word, "altra"]
    assert [(window.span_start, window.span_end) for window in windows] == [
        (0, 6),
        (7, 407),
        (408, 413),
    ]
    assert [window.position for window in windows] == [0, 1, 2]


def test_baseline_empty_body():
    assert baseline_windows("", count_words) == []
    assert baseline_windows("   \n\n \t \n", count_words) == []


def test_baseline_on_a_real_document():
    body = strip_front_matter((KNOWLEDGE_BASE / DOCUMENT).read_text(encoding="utf-8"))

    windows = baseline_windows(body, count_tokens)

    assert len(windows) > 1
    assert all(window.token_count <= WINDOW_TOKENS for window in windows)
    assert all(window.token_count == count_tokens(window.text) for window in windows)
    assert all(window.text == body[window.span_start : window.span_end] for window in windows)
    assert [window.position for window in windows] == list(range(len(windows)))
    assert uncovered(body, windows) == []
    assert windows[-1].span_end == len(body.rstrip())

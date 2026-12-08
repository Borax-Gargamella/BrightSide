r"""The fixed windows of the B0 baseline, the term of comparison of the evaluation.

The baseline does not look at the sections: it cuts the body of a document, the front matter taken
off and the headings left as they are written, into fixed windows of `WINDOW_TOKENS` tokens cut on
words. A window takes words in until the count of its text would go over `WINDOW_TOKENS`, unless it
holds nothing yet, and the window after it restarts from the last words of it that together make
`OVERLAP_TOKENS` tokens. The restart never lands where the window began, so that a window is never
made again: a word longer than a whole window makes a window on its own, and the window after that
one starts right after it.

Nothing is written on a window and nothing is taken out of it: the text of a window is exactly the
span of the body it was cut from, the spaces at its end taken off, and its token count is the count
of that text.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

WINDOW_TOKENS = 256
"""The most tokens a window holds."""

OVERLAP_TOKENS = 32
"""The tokens the window after takes back from the words at the end of the one before it."""

WORD = re.compile(r"\S+\s*")
"""A word and the spaces after it, what the body is cut on."""


@dataclass(frozen=True)
class BaselineWindow:
    """One window of the baseline, with where it was cut from.

    Args:
        position: The order of the window in the document, 0-based.
        text: The text of the window, exactly `body[span_start:span_end]`.
        span_start: The offset in the body of the first word of the window.
        span_end: The offset in the body of the end of the last word of the window.
        token_count: The tokens of `text`, counted with the counter the caller gives.
    """

    position: int
    text: str
    span_start: int
    span_end: int
    token_count: int


def baseline_windows(body: str, count_tokens: Callable[[str], int]) -> list[BaselineWindow]:
    """Cut `body` into the fixed windows of the B0 baseline, in the order the body writes them.

    Args:
        body: The body of the document, the front matter already taken off.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        list[BaselineWindow]: The windows, numbered from 0, each one no longer than
            `WINDOW_TOKENS` unless a single word does not fit into it. Nothing when the body has
            no words at all.
    """
    words = list(WORD.finditer(body))
    windows: list[BaselineWindow] = []
    start = 0
    while start < len(words):
        end = start
        while end < len(words):
            if count_tokens(_span(body, words, start, end + 1)) > WINDOW_TOKENS:
                break
            end += 1
        end = max(end, start + 1)
        windows.append(_window(body, words, start, end, len(windows), count_tokens))
        if end >= len(words):
            break
        start = _next_start(body, words, start, end, count_tokens)
    return windows


def _next_start(
    body: str, words: list[re.Match[str]], start: int, end: int, count_tokens: Callable[[str], int]
) -> int:
    """Where the window after the one from `start` to `end` begins.

    It begins with the last word of the window, and further back while the overlap does not reach
    `OVERLAP_TOKENS`; it never goes back to where the window began, so that a window is never made
    again, and a window of one word has nothing to give back.

    Args:
        body: The body the windows are cut from.
        words: The words of `body`, the way `WORD` reads them.
        start: The index of the first word of the window that has just been closed.
        end: The index after the last word of that window.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        int: The index the next window begins at, always past `start`.
    """
    if end == start + 1:
        return end
    begin = end - 1
    while begin > start + 1 and count_tokens(_span(body, words, begin, end)) < OVERLAP_TOKENS:
        begin -= 1
    return begin


def _window(
    body: str,
    words: list[re.Match[str]],
    start: int,
    end: int,
    position: int,
    count_tokens: Callable[[str], int],
) -> BaselineWindow:
    """The window made of the words from `start` to the one before `end`.

    Args:
        body: The body the windows are cut from.
        words: The words of `body`, the way `WORD` reads them.
        start: The index of the first word of the window.
        end: The index after the last word of the window.
        position: The order of the window in the document, 0-based.
        count_tokens: The counter that counts the tokens of a text.

    Returns:
        BaselineWindow: The window, with the span of the words it is made of and their count.
    """
    span_start = words[start].start()
    text = _span(body, words, start, end)
    return BaselineWindow(position, text, span_start, span_start + len(text), count_tokens(text))


def _span(body: str, words: list[re.Match[str]], start: int, end: int) -> str:
    """The text from the word at `start` to the one before `end`, the spaces at the end taken off.

    Args:
        body: The body the windows are cut from.
        words: The words of `body`, the way `WORD` reads them.
        start: The index of the first word of the span.
        end: The index after the last word of the span.

    Returns:
        str: The text of the span, exactly what the body holds between the two offsets.
    """
    return body[words[start].start() : words[end - 1].end()].rstrip()

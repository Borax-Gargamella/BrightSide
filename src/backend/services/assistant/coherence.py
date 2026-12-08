"""The deterministic check of semantic coherence a question passes before the safety filter.

A small model lets random keystrokes and strings of symbols through its safety filter, even when the
prompt shows the very same strings as examples to block. This check decides those cases without the
model: a message is incoherent when, symbols and punctuation taken away, nothing is left, or most of
its words cannot be Italian words. A word cannot be Italian when it is written in lower case and
has no vowel, when it is four letters or longer and less than a quarter of its letters are vowels,
or when the same letter comes three times in a row. Acronyms in upper case (`IVA`, `ISEE`, `GSE`),
words with digits and the units of measure the citizens write (`kw`, `kwh`) always count as words.

The check only ever says "incoherent" or "go on to the model": a message made of real words put
together without sense is left to the safety filter, which is asked as before.
"""

from __future__ import annotations

import re

VOWELS = set("aeiouàèéìíòóùú")
"""The vowels of Italian, the accented ones included."""

UNITS = frozenset({"kw", "kwh", "kwp", "mw", "mwh", "gw", "gwh", "wh", "pv", "cf", "ff", "ss"})
"""Lower-case words with no vowel that the citizens write anyway."""

MIN_VOWEL_SHARE = 0.25
"""The least share of vowels a word of four letters or more needs to count as Italian."""

MAX_IMPLAUSIBLE_SHARE = 0.5
"""From this share of words that cannot be Italian on, the whole message is incoherent."""

WORD = re.compile(r"[^\W_]+", re.UNICODE)
"""A run of letters or digits, the way the check splits a message."""

TRIPLE = re.compile(r"(.)\1\1")
"""The same character three times in a row."""


def plausible_word(word: str) -> bool:
    """Whether a word can be an Italian word, an acronym, a number or a unit of measure.

    Args:
        word: One run of letters or digits of the message.

    Returns:
        bool: False for a word that cannot be Italian, True otherwise.
    """
    if any(char.isdigit() for char in word):
        return True
    if len(word) > 1 and word.isupper():
        return True
    lower = word.lower()
    if TRIPLE.search(lower):
        return False
    if lower in UNITS:
        return True
    vowels = sum(char in VOWELS for char in lower)
    if vowels == 0:
        return len(lower) == 1
    return len(lower) < 4 or vowels / len(lower) >= MIN_VOWEL_SHARE


def is_incoherent(message: str) -> bool:
    """Whether a message has no sense the model needs to be asked about.

    Args:
        message: The question of the citizen, as written.

    Returns:
        bool: True when no word is left once symbols and punctuation are taken away, or when at
            least half of the words cannot be Italian words; False otherwise.
    """
    words = WORD.findall(message)
    if not words:
        return True
    implausible = sum(not plausible_word(word) for word in words)
    return implausible / len(words) >= MAX_IMPLAUSIBLE_SHARE

r"""The text a chunk is embedded with, and the hash a summary is pinned to (RAG Spec, step 5).

The text of a chunk is written with the title of its document on top, the heading path under it
when the chunk sits under a heading, a blank line, and the text of the chunk. The set a document
belongs to is not part of it: the caller passes the title of the document alone. The titles lose
the Markdown emphasis they are written with and the spaces at their edges, the rest of them is
left as it is written.

The images go out of the text: an inline image, an `<img>` tag, and a `<div>` that holds nothing
but an image. A line that is left with nothing on it is taken out with the blank lines around it,
never more than one of them; the words around an image taken out of a line keep the spaces they
have, and nothing at the edges of the text is kept either.

`content_hash` is the sha256 of that text, and it is what a summary is pinned to: a summary counts
only for the chunk whose text hashes to the same value.
"""

from __future__ import annotations

import hashlib
import re

DOCUMENT_LABEL = "Documento: "
"""The line the text opens with: the title of the document the chunk comes from."""

SECTION_LABEL = "Sezione: "
"""The line with the heading path, absent when the chunk comes from the preamble."""

HEADING_JOINER = " > "
"""What separates one heading of the path from the next one."""

EMPHASIS = re.compile(r"\*\*|__")
"""The Markdown emphasis the titles lose, the only thing taken off a title."""

IMAGE_ONLY_DIV = re.compile(r"<div[^>]*>\s*<img\b[^>]*/?>\s*</div\s*>", re.IGNORECASE | re.DOTALL)
"""A `div` holding one image and nothing else, which goes out whole with the image."""

IMG_TAG = re.compile(r"<img\b[^>]*/?>", re.IGNORECASE)
"""An image written as a tag of raw HTML."""

MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
"""An inline image, the only Markdown thing taken out of the text."""

BLANK_RUN = re.compile(r"\n{3,}")
"""More than one blank line in a row, what an image taken out of a line leaves behind."""

BLANK_LINE = "\n\n"
"""What separates the text from the lines of the prefix, and two paragraphs."""


def build_embed_text(document_title: str, heading_path: list[str], text: str) -> str:
    """The text `text` is embedded with, the title and the heading path written on top of it.

    Args:
        document_title: The title of the document the chunk comes from, the set alone left out.
        heading_path: The headings the chunk sits under, from the top of the document down to it;
            empty for a chunk of the preamble, which gets no `Sezione:` line.
        text: The text of the chunk, the images taken out of it.

    Returns:
        str: The title line, the heading line when there is one, a blank line and the text.
    """
    lines = [f"{DOCUMENT_LABEL}{_title(document_title)}"]
    if heading_path:
        path = HEADING_JOINER.join(_title(heading) for heading in heading_path)
        lines.append(f"{SECTION_LABEL}{path}")
    return "\n".join([*lines, "", _text(text)])


def content_hash(embed_text: str) -> str:
    """The sha256 of `embed_text`, the hex digest a summary is pinned to.

    Args:
        embed_text: The text of a chunk, the way `build_embed_text` builds it.

    Returns:
        str: The 64 characters of the digest of the UTF-8 bytes of the text.
    """
    return hashlib.sha256(embed_text.encode("utf-8")).hexdigest()


def _title(title: str) -> str:
    """The title without the Markdown emphasis it is written with and without edge spaces.

    Args:
        title: The title of a document or of a section, the way the document writes it.

    Returns:
        str: The title with `**` and `__` taken out and the spaces at its edges taken off.
    """
    return EMPHASIS.sub("", title).strip()


def _text(text: str) -> str:
    """The text with the images taken out and the blank lines they leave behind collapsed.

    Args:
        text: The text of the chunk, the way the chunker wrote it.

    Returns:
        str: The same text without the images, never with more than one blank line in a row and
            with nothing at its edges.
    """
    cleaned = IMAGE_ONLY_DIV.sub("", text)
    cleaned = IMG_TAG.sub("", cleaned)
    cleaned = MD_IMAGE.sub("", cleaned)
    return BLANK_RUN.sub(BLANK_LINE, cleaned).strip()

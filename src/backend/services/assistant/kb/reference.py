"""The reference sources document: the rows of its area tables, and the number of each document.

Only the tables written under an `### Area X` heading are the sources of the knowledge base: the
tables of the other sections describe documents that are not written yet and have other columns.
The parser gives the structure, which heading a table sits under and which rows are the body of a
table; the text of a cell is the slice of the source line between the pipes that separate the
columns, so that the Markdown a cell is written with stays exactly as it is. A pipe escaped with a
backslash belongs to the cell it is written in and does not split it.

The number of a row is the number the documents that come from it are named after: `17a` and
`17b` are the two documents of row 17, and they share its area and its parts to index.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from markdown_it import MarkdownIt

COLUMNS = 8
"""How many columns an area table has: number, document, url, parts, requirements, status,
licence and review."""

_AREA_HEADING = re.compile(r"Area ([A-Z])\b")
"""The heading a table must sit under to be a table of sources: the letter is the area."""

_UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")
r"""The pipe that separates two columns, as opposed to the `\|` written inside a cell."""

_LEADING_NUMBER = re.compile(r"\d+")
"""The number a knowledge base file is named after, at the beginning of its name."""


@dataclass(frozen=True)
class ReferenceRow:
    """One source of the knowledge base, as the reference document writes it.

    Args:
        number: The number of the row, the one the document files are named after.
        area: The letter of the area the row is written under, `A` to `G`.
        title: The `Documento` cell, Markdown kept as written (bold and links).
        url: The `URL ufficiale` cell as written, a link or the note that stands for it.
        parts_to_index: The `Parti da indicizzare` cell, text exactly as written (stripped).
        requirements: The `Requisiti` cell.
        status: The `Stato al 29/11/2026` cell.
        licence: The `Licenza/riuso` cell.
        review: The `Scadenza o revisione del chunk` cell.
    """

    number: int
    area: str
    title: str
    url: str
    parts_to_index: str
    requirements: str
    status: str
    licence: str
    review: str


def _parser() -> MarkdownIt:
    """The parser of the reference document: CommonMark, with tables.

    Returns:
        The `MarkdownIt` parser used to read the area tables.
    """
    return MarkdownIt("commonmark").enable("table")


def _area(heading: str) -> str:
    """The area a heading opens, or nothing when it opens a section and not an area.

    Args:
        heading: The text of the heading, without the leading `#`.

    Returns:
        str: The letter of the area, or an empty string.
    """
    match = _AREA_HEADING.match(heading.strip())
    return match.group(1) if match else ""


def _cells(line: str) -> list[str]:
    """The cells of a table row, as they are written in its source line.

    The Markdown of a cell is kept as it is: the line is split on the pipes that separate the
    columns only, and the pipes escaped with a backslash are given back as they were written.

    Args:
        line: The source line of the row, the leading and trailing pipes included.

    Returns:
        list[str]: The cells, stripped, in the order they are written.
    """
    line = line.strip()
    if line.startswith("|") and line.endswith("|"):
        line = line[1:-1]
    return [cell.replace("\\|", "|").strip() for cell in _UNESCAPED_PIPE.split(line)]


def _row(line: str, area: str) -> ReferenceRow | None:
    """The source a table row describes, or nothing when it does not have every column.

    Args:
        line: The source line of the row.
        area: The letter of the area the table is written under.

    Returns:
        ReferenceRow | None: The row, or None when it has another number of columns.
    """
    cells = _cells(line)
    if len(cells) != COLUMNS:
        return None
    number, title, url, parts, requirements, status, licence, review = cells
    return ReferenceRow(
        number=int(number),
        area=area,
        title=title,
        url=url,
        parts_to_index=parts,
        requirements=requirements,
        status=status,
        licence=licence,
        review=review,
    )


def _rows(tokens: list, area: str, lines: list[str]) -> Iterator[ReferenceRow]:
    """Yield the body rows of one table, in the order they are written.

    The header row is left out: it is the row the parser puts in the head of the table, and it
    never starts with a number.

    Args:
        tokens: The tokens of the document, from the opening token of the table on.
        area: The letter of the area the table is written under.
        lines: The lines of the whole document.

    Yields:
        ReferenceRow: One source per row, skipped when it does not have every column.
    """
    for token in tokens:
        if token.type == "table_close":
            return
        if token.type != "tbody_open" or token.map is None:
            continue
        for line in lines[token.map[0] : token.map[1]]:
            row = _row(line, area)
            if row is not None:
                yield row


def parse_reference(markdown: str) -> list[ReferenceRow]:
    """Read the area tables of the reference sources document.

    The tables of the sections that are not an area are left out, and so is every row that does not
    have the eight columns of an area table.

    Args:
        markdown: The whole text of the reference document.

    Returns:
        list[ReferenceRow]: The sources, in the order they are written in the document.
    """
    lines = markdown.split("\n")
    tokens = _parser().parse(markdown)

    rows: list[ReferenceRow] = []
    area = ""
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            following = tokens[index + 1] if index + 1 < len(tokens) else None
            text = following.content if following is not None and following.type == "inline" else ""
            area = _area(text)
        elif token.type == "table_open" and area:
            rows.extend(_rows(tokens[index:], area, lines))
    return rows


def document_number(file_name: str) -> int:
    """Read the number of the reference row a knowledge base document comes from.

    The documents that split one row share its number: `17a_ARERA_pagina-Bonus-sociale.md` and
    `17b_ARERA-Del-2-2026-R-com_soglia-ISEE-bonus.md` both come from row 17.

    Args:
        file_name: The name of the file, without its folder.

    Returns:
        int: The number the name starts with.

    Raises:
        ValueError: When the name does not start with a number.
    """
    match = _LEADING_NUMBER.match(file_name)
    if match is None:
        raise ValueError(f"{file_name} does not start with the number of its reference row")
    return int(match.group())

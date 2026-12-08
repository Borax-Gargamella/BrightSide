r"""The chunks the sections of a document are cut into (RAG Spec, ingestion step 4).

A section that fits into `MAX_TOKENS` makes one chunk on its own and a chunk never mixes the
blocks of two sections; a bigger one is filled block by block up to `TARGET_TOKENS` and gives the
last block it used to the chunk that follows, more of it when that block is shorter than
`MIN_OVERLAP_TOKENS`. A single block that does not fit is cut on its own, tables by rows with the
header kept, code by lines, prose on sentence boundaries. The unit tests count words, the last one
counts the real tokens of the documents of the knowledge base.
"""

from pathlib import Path

from services.assistant.kb.chunker import (
    MAX_TOKENS,
    MIN_OVERLAP_TOKENS,
    TARGET_TOKENS,
    ChunkDraft,
    chunk_document,
)
from services.assistant.kb.markdown_tree import Block, DocumentTree, parse_document
from services.assistant.kb.validation import count_tokens

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base" / "kb"
"""The folder of the knowledge base documents of the repository."""

BLOCKS = ["b0", "b1", "b2", "b3", "b4"]
"""The markers of the blocks of `DOCUMENT_LONG`, one per block."""

DOCUMENT_LONG = "# Titolo\n\n" + "\n\n".join(f"{m} word" for m in BLOCKS) + "\n"
"""A document with one section and five blocks, used by the tests that need no splitting."""


def count_words(text: str) -> int:
    """The words of `text`, standing in for the real counter in the unit tests."""
    return len(text.split())


def words(marker: str, count: int) -> str:
    """A text of `count` words, the first one being `marker`."""
    return " ".join([marker, *(f"word{i}" for i in range(count - 1))])


def sentence(marker: str, count: int) -> str:
    """A sentence of `count` words, the first one being `marker`."""
    return f"{words(marker, count)}."


def document_with(blocks: list[str]) -> str:
    """A document with one heading and the blocks given, each one on its own."""
    return "# Titolo\n\n" + "\n\n".join(blocks) + "\n"


def blocks_of(tree: DocumentTree) -> list[Block]:
    """Every block of the tree, in the order the tree walks them."""
    return [block for section in tree.walk() for block in section.blocks]


def markers(chunk: ChunkDraft) -> list[str]:
    """The marker of every block the chunk is made of, in the order they are written."""
    return [block.split()[0] for block in chunk.text.split("\n\n")]


def test_chunker_small_section_is_one_chunk():
    tree = parse_document("# Titolo\n\nPrimo blocco.\n\nSecondo blocco.\n")

    chunks = chunk_document(tree, count_words)

    assert [chunk.text for chunk in chunks] == ["Primo blocco.\n\nSecondo blocco."]
    assert [chunk.token_count for chunk in chunks] == [4]
    assert [(chunk.section_position, chunk.heading_path) for chunk in chunks] == [(0, ["Titolo"])]


def test_chunker_heading_only_section_has_no_chunk():
    tree = parse_document(
        "# Solo titolo\n\n## Sotto\n\nTesto.\n\n## Vuoto\n\n![gatto](gatto.png)\n"
    )

    chunks = chunk_document(tree, count_words)

    assert [chunk.heading_path for chunk in chunks] == [["Solo titolo", "Sotto"]]
    assert [chunk.section_position for chunk in chunks] == [1]


def test_chunker_never_crosses_sections():
    tree = parse_document(
        "# Uno\n\n" + words("uno", 300) + "\n\n# Due\n\n" + words("due", 300) + "\n"
    )

    chunks = chunk_document(tree, count_words)

    assert [chunk.heading_path for chunk in chunks] == [["Uno"], ["Due"]]
    assert [chunk.section_position for chunk in chunks] == [0, 1]
    assert [chunk.text for chunk in chunks] == [words("uno", 300), words("due", 300)]


def test_chunker_splits_long_section_near_target():
    tree = parse_document(document_with([words(marker, 128) for marker in BLOCKS]))

    chunks = chunk_document(tree, count_words)

    assert [chunk.token_count for chunk in chunks] == [384, 384]
    assert [markers(chunk) for chunk in chunks] == [BLOCKS[:3], BLOCKS[2:]]
    assert all(chunk.token_count <= TARGET_TOKENS for chunk in chunks)
    assert all(chunk.token_count >= TARGET_TOKENS - 128 for chunk in chunks)


def test_chunker_overlap_is_one_block():
    tree = parse_document(document_with([words(marker, 128) for marker in BLOCKS]))

    chunks = chunk_document(tree, count_words)

    assert [markers(chunk) for chunk in chunks] == [BLOCKS[:3], BLOCKS[2:]]
    assert markers(chunks[0])[-1] == markers(chunks[1])[0]


def test_chunker_short_overlap_block_takes_previous_blocks():
    short = words("c", 10)
    blocks = [words("a", 200), words("b", 170), short, words("d", 200), words("e", 100)]
    tree = parse_document(document_with(blocks))

    chunks = chunk_document(tree, count_words)

    assert [markers(chunk) for chunk in chunks] == [["a", "b", "c"], ["b", "c", "d"], ["d", "e"]]
    assert count_words(short) < MIN_OVERLAP_TOKENS
    assert chunks[1].text.startswith("b ")
    assert chunks[2].text.startswith("d ")
    assert chunks[0].token_count <= TARGET_TOKENS


def test_chunker_splits_gfm_table_by_rows_with_header():
    header = "| " + words("header", 1) + " |"
    rows = ["| " + words(f"r{i}", 150) + " |" for i in range(6)]
    tree = parse_document(document_with(["\n".join([header, "| --- |", *rows])]))

    chunks = chunk_document(tree, count_words)

    assert len(chunks) == 3
    assert all(chunk.text.startswith(header + "\n| --- |") for chunk in chunks)
    assert all(chunk.token_count <= TARGET_TOKENS for chunk in chunks)
    assert [row.split()[1] for chunk in chunks for row in chunk.text.splitlines()[2:]] == [
        f"r{i}" for i in range(6)
    ]


def test_chunker_splits_html_table_by_rows_with_header():
    head = "<tr><td>" + words("header", 1) + "</td></tr>"
    rows = [f"<tr><td>{words(f'r{i}', 150)}</td></tr>" for i in range(6)]
    tree = parse_document(document_with(["\n".join(["<table>", head, *rows, "</table>"])]))

    chunks = chunk_document(tree, count_words)

    assert len(chunks) == 3
    assert all(chunk.text.startswith("<table>\n" + head) for chunk in chunks)
    assert all(chunk.text.endswith("</table>") for chunk in chunks)
    assert all(chunk.token_count <= TARGET_TOKENS for chunk in chunks)
    assert [row.split()[0] for chunk in chunks for row in chunk.text.splitlines()[2:-1]] == [
        f"<tr><td>r{i}" for i in range(6)
    ]


def test_chunker_splits_code_by_lines():
    lines = ["```python"] + [words(f"line{i}", 100) for i in range(8)] + ["```"]
    tree = parse_document(document_with(["\n".join(lines)]))

    chunks = chunk_document(tree, count_words)

    assert len(chunks) == 3
    assert all(chunk.token_count <= TARGET_TOKENS for chunk in chunks)
    assert [line.split()[0] for chunk in chunks for line in chunk.text.splitlines()] == [
        line.split()[0] for line in lines
    ]


def test_chunker_splits_long_paragraph_by_sentences():
    tree = parse_document(
        document_with([f"{sentence('uno', 200)} {sentence('due', 450)} {sentence('tre', 200)}"])
    )

    chunks = chunk_document(tree, count_words)

    assert len(chunks) == 3
    assert all(chunk.token_count <= TARGET_TOKENS for chunk in chunks)
    assert chunks[0].text.startswith("uno ")
    assert chunks[1].text.startswith("due ")
    assert not chunks[2].text.startswith("tre ")
    assert chunks[2].text.endswith("word198.")


def test_chunker_leaves_images_out():
    tree = parse_document(
        "# Testo\n\n![cane](cane.png)\n\nTesto sotto.\n\n# Immagine\n\n![gatto](gatto.png)\n"
    )

    chunks = chunk_document(tree, count_words)

    assert [(chunk.section_position, chunk.heading_path) for chunk in chunks] == [(0, ["Testo"])]
    assert chunks[0].text == "Testo sotto."
    assert "![" not in chunks[0].text


def test_chunker_positions_are_sequential():
    tree = parse_document(
        "# Uno\n\n"
        + "\n\n".join(words(marker, 128) for marker in BLOCKS)
        + "\n\n# Due\n\n"
        + words("due", 20)
        + "\n"
    )

    chunks = chunk_document(tree, count_words)

    assert [chunk.position for chunk in chunks] == list(range(len(chunks)))
    assert [chunk.section_position for chunk in chunks] == [0, 0, 1]


def test_chunker_spans_cover_used_blocks():
    tree = parse_document(
        "# Uno\n\nPrimo blocco.\n\nSecondo blocco.\n\n# Due\n\n![cane](cane.png)\n\nTerzo.\n\n"
        "# Tre\n\n" + document_with([words("lunghi", 300)]).split("\n\n", 1)[1]
    )

    chunks = chunk_document(tree, count_words)
    first, second, image, third, long_block = blocks_of(tree)

    assert len(chunks) == 3
    assert (chunks[0].span_start, chunks[0].span_end) == (first.span[0], second.span[1])
    assert (chunks[1].span_start, chunks[1].span_end) == third.span
    assert not chunks[1].span_start <= image.span[0] < chunks[1].span_end
    assert [(chunk.span_start, chunk.span_end) for chunk in chunks[2:]] == [long_block.span] * len(
        chunks[2:]
    )


def test_chunker_on_every_knowledge_base_document():
    files = sorted(KNOWLEDGE_BASE.glob("*.md"))
    assert files

    seen = 0
    for path in files:
        tree = parse_document(path.read_text(encoding="utf-8"))
        headings = {section.position: section.heading_path for section in tree.walk()}
        chunks = chunk_document(tree, count_tokens)
        seen += len(chunks)
        for chunk in chunks:
            assert chunk.text, path.name
            assert chunk.token_count <= MAX_TOKENS, (path.name, chunk.position, chunk.token_count)
            assert chunk.token_count == count_tokens(chunk.text)
            assert chunk.heading_path == headings[chunk.section_position], (
                path.name,
                chunk.position,
            )

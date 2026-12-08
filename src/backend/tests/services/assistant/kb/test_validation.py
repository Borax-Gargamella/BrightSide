"""The validation rules of the knowledge base documents (RAG Spec, ingestion step 1).

The oracle is the specification of the step: blocking issues stop the index build, warnings are
reported only. Headings inside a fenced code block are not headings, and the front matter is
neither a heading nor part of the counted body.
"""

from pathlib import Path

from services.assistant.kb.validation import (
    CHUNK_TOKENS,
    LARGE_SECTION_TOKENS,
    LONG_HEADING_CHARS,
    Issue,
    count_tokens,
    validate_document,
    validate_file,
)

SENTENCE = "Il cittadino può richiedere il contributo per l'impianto fotovoltaico sul tetto."
"""Italian sentence repeated to build bodies long enough to cross a threshold."""


def long_body(target: int) -> str:
    """Paragraphs of `SENTENCE`, the first body that goes over `target` tokens."""
    body = SENTENCE
    while count_tokens(body) <= target:
        body += "\n\n" + SENTENCE
    return body


def codes(issues: list[Issue]) -> list[tuple[str, int | None]]:
    """The `(code, line)` pairs of `issues`, for the assertions on the exact code and line."""
    return [(issue.code, issue.line) for issue in issues]


def test_validate_empty_heading_is_blocking(tmp_path: Path):
    report = validate_document("# Titolo\n\nTesto.\n\n## \n\nAltro testo.\n", tmp_path)

    assert codes(report.blocking) == [("EMPTY_HEADING", 5)]
    assert report.warnings == []


def test_validate_heading_of_only_symbols_is_blocking(tmp_path: Path):
    report = validate_document("# Titolo\n\nTesto.\n\n## 《\n\nAltro testo.\n", tmp_path)

    assert codes(report.blocking) == [("EMPTY_HEADING", 5)]
    assert report.warnings == []


def test_validate_missing_image_is_blocking(tmp_path: Path):
    report = validate_document(
        "# Titolo\n\nTesto con ![un'immagine](imgs/cane.png) in linea.\n",
        tmp_path,
    )

    assert report.blocking == [Issue("MISSING_IMAGE", 3, "imgs/cane.png")]
    assert report.warnings == []


def test_validate_html_img_missing_is_blocking(tmp_path: Path):
    text = (
        "# Titolo\n\nTesto.\n\n<table>\n"
        '<tr><td><img src="imgs/gatto.png" alt="Gatto"></td></tr>\n'
        "</table>\n"
    )

    report = validate_document(text, tmp_path)

    assert report.blocking == [Issue("MISSING_IMAGE", 6, "imgs/gatto.png")]
    assert report.warnings == []


def test_validate_existing_image_is_valid(tmp_path: Path):
    (tmp_path / "imgs").mkdir()
    (tmp_path / "imgs" / "cane.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    text = "# Titolo\n\nTesto con ![un'immagine](imgs/cane.png) in linea.\n"

    report = validate_document(text, tmp_path)

    assert report.blocking == []
    assert report.warnings == []
    assert report.info == {"tokens": count_tokens(text), "headings": 1, "images": 1}


def test_validate_remote_and_data_images_are_not_checked(tmp_path: Path):
    text = (
        "# Titolo\n\n![fuori](https://example.com/x.png)\n\n![dati](data:image/png;base64,AAAA)\n"
    )

    report = validate_document(text, tmp_path)

    assert report.blocking == []
    assert report.warnings == []
    assert report.info["images"] == 2


def test_validate_no_headings_over_512_tokens_is_blocking(tmp_path: Path):
    body = long_body(CHUNK_TOKENS) + "\n"

    assert count_tokens(body) > CHUNK_TOKENS

    report = validate_document(body, tmp_path)

    assert codes(report.blocking) == [("NO_HEADINGS_OVER_ONE_CHUNK", None)]
    assert report.warnings == []


def test_validate_no_headings_under_512_tokens_is_valid(tmp_path: Path):
    body = long_body(200) + "\n"

    assert count_tokens(body) < CHUNK_TOKENS

    report = validate_document(body, tmp_path)

    assert report.blocking == []
    assert report.warnings == []


def test_validate_not_utf8_is_blocking(tmp_path: Path):
    path = tmp_path / "documento.md"
    path.write_bytes(b"# Titolo\n\nTesto non decodificabile \xff\xfe in UTF-8.\n")

    report = validate_file(path, tmp_path)

    assert codes(report.blocking) == [("NOT_UTF8", None)]
    assert report.blocking[0].detail == "documento.md"
    assert report.warnings == []


def test_validate_skipped_level_is_warning(tmp_path: Path):
    report = validate_document(
        "# Titolo\n\nTesto.\n\n## Sezione uno\n\nTesto.\n\n#### Sezione due\n\nTesto.\n",
        tmp_path,
    )

    assert report.blocking == []
    assert codes(report.warnings) == [("SKIPPED_LEVEL", 9)]


def test_validate_duplicate_sibling_is_warning(tmp_path: Path):
    report = validate_document(
        "# Titolo\n\n## Sezione\n\nTesto.\n\n## Sezione\n\nAltro testo.\n",
        tmp_path,
    )

    assert report.blocking == []
    assert codes(report.warnings) == [("DUPLICATE_SIBLING", 7)]


def test_validate_large_section_is_warning(tmp_path: Path):
    text = "# Titolo\n\n" + long_body(LARGE_SECTION_TOKENS) + "\n"

    assert count_tokens(text) > LARGE_SECTION_TOKENS

    report = validate_document(text, tmp_path)

    assert report.blocking == []
    assert codes(report.warnings) == [("LARGE_SECTION", 1)]


def test_validate_long_heading_is_warning(tmp_path: Path):
    heading = (
        "Il cittadino può richiedere il contributo per l'impianto fotovoltaico " + "sul tetto " * 20
    )

    assert len(heading) > LONG_HEADING_CHARS

    report = validate_document("# " + heading + "\n\nTesto.\n", tmp_path)

    assert report.blocking == []
    assert codes(report.warnings) == [("LONG_HEADING", 1)]


def test_validate_no_h1_is_warning(tmp_path: Path):
    report = validate_document("## Sezione\n\nTesto.\n", tmp_path)

    assert report.blocking == []
    assert codes(report.warnings) == [("NO_H1", None)]


def test_validate_heading_inside_code_fence_is_ignored(tmp_path: Path):
    text = "# Titolo\n\nTesto.\n\n```markdown\n# non un titolo\n## \n```\n\n## Sotto\n\nTesto.\n"

    report = validate_document(text, tmp_path)

    assert report.blocking == []
    assert report.warnings == []
    assert report.info == {"tokens": count_tokens(text), "headings": 2, "images": 0}


def test_validate_front_matter_is_not_a_heading(tmp_path: Path):
    body = "\n# Titolo vero\n\nTesto.\n"

    report = validate_document("---\n# commento yaml\ntitolo: Titolo\n---\n" + body, tmp_path)

    assert report.blocking == []
    assert report.warnings == []
    assert report.info == {"tokens": count_tokens(body), "headings": 1, "images": 0}


def test_validate_valid_document_has_no_issues(tmp_path: Path):
    (tmp_path / "cane.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    body = (
        "\n"
        "# Titolo vero\n"
        "\n"
        "Testo con ![un'immagine](cane.png) in linea.\n"
        "\n"
        "## Sotto\n"
        "\n"
        "| Colonna | Valore |\n"
        "| --- | --- |\n"
        "| riga | valore |\n"
    )

    report = validate_document("---\ntitolo: Titolo\n---\n" + body, tmp_path)

    assert report.blocking == []
    assert report.warnings == []
    assert report.info == {"tokens": count_tokens(body), "headings": 2, "images": 1}

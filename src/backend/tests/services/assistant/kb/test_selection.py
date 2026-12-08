"""What the copy of the knowledge base takes with it: the documents and the images they reference.

The oracle is the rule of the copy: only the Markdown documents written in the root of the source
folder, only the images those documents reference, nothing else. Every copy keeps the path the
file has in the source folder and is byte identical to it, and the report lists what was copied,
what no document references and what was not found.
"""

from pathlib import Path

from services.assistant.kb.selection import CopyReport, copy_documents, referenced_images

PNG = b"\x89PNG\r\n\x1a\nfake"
"""The bytes of a fake image file."""

JPEG = b"\xff\xd8\xff\xe0fake"
"""The bytes of another fake image file."""


def write_document(path: Path, text: str) -> None:
    """Writes `text` into `path` as UTF-8, creating the parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_image(path: Path, content: bytes) -> None:
    """Writes the bytes `content` into `path`, creating the parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def written_files(folder: Path) -> list[str]:
    """The files `folder` holds, as paths relative to it, in alphabetical order."""
    return sorted(
        path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
    )


def test_copy_skips_orphan_images(tmp_path: Path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    write_document(src / "doc.md", "Testo.\n\n![un'immagine](imgs/doc/kept.png)\n")
    write_image(src / "imgs" / "doc" / "kept.png", PNG)
    write_image(src / "imgs" / "doc" / "orphan.jpg", JPEG)
    write_image(src / "imgs" / "altro" / "orphan.png", PNG)

    report = copy_documents(src, dst)

    assert written_files(dst) == ["doc.md", "imgs/doc/kept.png"]
    assert report == CopyReport(
        documents=["doc.md"],
        images=["imgs/doc/kept.png"],
        orphan_images=["imgs/altro/orphan.png", "imgs/doc/orphan.jpg"],
        missing_images=[],
    )
    assert (dst / "imgs" / "doc" / "kept.png").read_bytes() == PNG


def test_copy_keeps_referenced_images(tmp_path: Path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    write_document(
        src / "doc.md",
        '# Titolo\n\n![la prima](imgs/doc/uno.png)\n\n<p><img SRC="imgs/doc/due.jpg"></p>\n\n'
        "Testo con ![la terza](imgs/doc/tre.png 'titolo') in linea.\n",
    )
    write_image(src / "imgs" / "doc" / "uno.png", PNG)
    write_image(src / "imgs" / "doc" / "due.jpg", JPEG)
    write_image(src / "imgs" / "doc" / "tre.png", PNG)

    report = copy_documents(src, dst)

    assert written_files(dst) == [
        "doc.md",
        "imgs/doc/due.jpg",
        "imgs/doc/tre.png",
        "imgs/doc/uno.png",
    ]
    for name in ("uno.png", "due.jpg", "tre.png"):
        assert (dst / "imgs" / "doc" / name).read_bytes() == (
            src / "imgs" / "doc" / name
        ).read_bytes()
    assert report == CopyReport(
        documents=["doc.md"],
        images=["imgs/doc/due.jpg", "imgs/doc/tre.png", "imgs/doc/uno.png"],
        orphan_images=[],
        missing_images=[],
    )


def test_copy_ignores_non_markdown_folders(tmp_path: Path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    write_document(src / "doc.md", "Testo.\n\n![un'immagine](imgs/doc/kept.png)\n")
    write_image(src / "imgs" / "doc" / "kept.png", PNG)
    for folder in ("html_pdf", "logs", "scripts", ".venv"):
        write_document(src / folder / "figura.md", "![figura](figura.png)\n")
        write_image(src / folder / "figura.png", PNG)
    write_image(src / "nota.txt", PNG)

    report = copy_documents(src, dst)

    assert written_files(dst) == ["doc.md", "imgs/doc/kept.png"]
    assert report == CopyReport(
        documents=["doc.md"],
        images=["imgs/doc/kept.png"],
        orphan_images=[],
        missing_images=[],
    )


def test_copy_keeps_files_already_in_destination(tmp_path: Path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    write_document(src / "doc.md", "Testo.\n\n![un'immagine](imgs/doc/kept.png)\n")
    write_image(src / "imgs" / "doc" / "kept.png", PNG)
    write_document(dst / "vecchio.md", "Già nella destinazione.\n")
    write_image(dst / "imgs" / "vecchio" / "vecchio.png", JPEG)

    report = copy_documents(src, dst)

    assert written_files(dst) == [
        "doc.md",
        "imgs/doc/kept.png",
        "imgs/vecchio/vecchio.png",
        "vecchio.md",
    ]
    assert (dst / "vecchio.md").read_text(encoding="utf-8") == "Già nella destinazione.\n"
    assert (dst / "imgs" / "vecchio" / "vecchio.png").read_bytes() == JPEG
    assert report == CopyReport(
        documents=["doc.md"],
        images=["imgs/doc/kept.png"],
        orphan_images=[],
        missing_images=[],
    )


def test_referenced_images_reads_markdown_and_html():
    text = (
        "# Titolo\n\n"
        "Testo con ![la prima](imgs/uno.png) in linea.\n\n"
        '[![la seconda](imgs/due.png "titolo")](https://example.com)\n\n'
        "<p><img SRC=\"imgs/tre.png\" alt='la terza'></p>\n\n"
        "Testo con <img src='imgs/quattro.png'> in linea.\n\n"
        "<table>\n<tr><td><img src='imgs/cinque.png'></td></tr>\n</table>\n"
        "\n![la prima, di nuovo](imgs/uno.png)\n"
    )

    assert referenced_images(text) == [
        "imgs/uno.png",
        "imgs/due.png",
        "imgs/tre.png",
        "imgs/quattro.png",
        "imgs/cinque.png",
    ]


def test_referenced_images_ignores_code_fences_and_urls():
    text = (
        "# Titolo\n\n"
        "```\n"
        "![nella recinzione](imgs/recinzione.png)\n\n"
        '<img src="imgs/html-nel-codice.png">\n'
        "```\n\n"
        "![remoto](https://example.com/x.png)\n\n"
        "![remoto](http://example.com/y.png)\n\n"
        "![dati](data:image/png;base64,AAAA)\n\n"
        "Testo con ![vero](imgs/vero.png) in linea.\n"
    )

    assert referenced_images(text) == ["imgs/vero.png"]


def test_copy_reports_missing_and_outside_images(tmp_path: Path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    write_document(
        src / "doc.md",
        "Testo.\n\n![che c'è](imgs/ci.png)\n\n![mancante](imgs/mancante.png)\n\n"
        "![fuori](../fuori.png)\n",
    )
    write_image(src / "imgs" / "ci.png", PNG)
    write_image(tmp_path / "fuori.png", PNG)

    report = copy_documents(src, dst)

    assert written_files(dst) == ["doc.md", "imgs/ci.png"]
    assert report == CopyReport(
        documents=["doc.md"],
        images=["imgs/ci.png"],
        orphan_images=[],
        missing_images=["../fuori.png", "imgs/mancante.png"],
    )

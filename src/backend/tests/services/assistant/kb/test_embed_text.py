r"""The text a chunk is embedded with, and the hash a summary is pinned to (RAG Spec, step 5).

Every chunk reaches the embedding model with the title of its document and its heading path
written on top of it, the headings joined by ` > `, and its text underneath, after a blank line.
The set a document belongs to is not part of the text, the caller passes the title alone. The
images go out of the text and the blank lines they leave behind are collapsed; a summary counts
only for the chunk whose text hashes to the same value.
"""

import hashlib

from services.assistant.kb.embed_text import build_embed_text, content_hash

SET_NAME = "ENEA"
"""The set the document of these tests belongs to, which never reaches the text."""


def test_embed_text_prefix_format():
    assert build_embed_text("Guida rapida", ["Capitolo 1", "Sezione 2"], "Testo del chunk.") == (
        "Documento: Guida rapida\nSezione: Capitolo 1 > Sezione 2\n\nTesto del chunk."
    )


def test_embed_text_without_heading_path_has_no_section_line():
    assert build_embed_text("Guida rapida", [], "Testo del chunk.") == (
        "Documento: Guida rapida\n\nTesto del chunk."
    )


def test_embed_text_strips_images():
    text = (
        "Parola prima.\n"
        "\n"
        "![Gatto](imgs/gatto.png)\n"
        "\n"
        "Parola dopo ![Cane](imgs/cane.png) in mezzo.\n"
        "\n"
        'Un tag <img src="imgs/uomo.png" alt="Uomo" /> in mezzo al testo.\n'
        "\n"
        '<div style="text-align: center;"><img src="imgs/tavola.png" width="56%"></div>\n'
        "\n"
        "Parola in fondo.\n"
    )

    assert build_embed_text("Titolo", ["Sezione"], text) == (
        "Documento: Titolo\nSezione: Sezione\n\n"
        "Parola prima.\n\n"
        "Parola dopo  in mezzo.\n\n"
        "Un tag  in mezzo al testo.\n\n"
        "Parola in fondo."
    )


def test_embed_text_strips_emphasis_from_titles():
    title = "  **Guida** rapida __forte__  "
    path = ["**Capitolo** 1", "Sezione `codice`", "Sottosezione __ancora__"]

    assert build_embed_text(title, path, "Testo.") == (
        "Documento: Guida rapida forte\n"
        "Sezione: Capitolo 1 > Sezione `codice` > Sottosezione ancora\n"
        "\n"
        "Testo."
    )


def test_embed_text_excludes_set_name():
    built = build_embed_text("Guida rapida", ["Capitolo 1"], "Testo del chunk.")

    assert built.splitlines()[0] == "Documento: Guida rapida"
    assert SET_NAME not in built


def test_content_hash_is_sha256_hex():
    text = build_embed_text("Guida rapida", ["Capitolo 1"], "Testo del chunk.")

    assert content_hash(text) == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert len(content_hash(text)) == 64
    assert all(char in "0123456789abcdef" for char in content_hash(text))


def test_content_hash_changes_with_heading_path():
    text = "Testo del chunk."
    preamble = build_embed_text("Guida rapida", [], text)
    first = build_embed_text("Guida rapida", ["Capitolo 1"], text)
    second = build_embed_text("Guida rapida", ["Capitolo 2"], text)

    assert content_hash(first) != content_hash(second)
    assert content_hash(preamble) != content_hash(first)
    assert content_hash(first) == content_hash(
        build_embed_text("Guida rapida", ["Capitolo 1"], text)
    )

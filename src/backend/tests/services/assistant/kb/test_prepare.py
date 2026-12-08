"""The copy of the knowledge base the index is built on: normalize, select, copy, validate.

The documents are the Markdown files written in the root of the source folder, each one normalized
and reduced to the parts its rules keep; a document the rules exclude is left behind with the
images nothing references any more, and what the target holds of a previous run goes away. The
report says what was done, in the same way on every run.
"""

from pathlib import Path

import pytest

from services.assistant.kb.prepare import (
    DocumentReport,
    PrepareReport,
    prepare_knowledge_base,
    write_report,
)
from services.assistant.kb.scope import Part, Rule, load_scope
from services.assistant.kb.structure import (
    CORRECTION,
    LEVEL,
    REWRITE,
    Correction,
    Rewrite,
    StructureChange,
)
from services.assistant.kb.validation import Issue

PNG = b"\x89PNG\r\n\x1a\nfake"
"""The bytes of a fake image file."""

JPEG = b"\xff\xd8\xff\xe0fake"
"""The bytes of another fake image file."""

ALPHA = (
    "# 1. La detrazione\n"
    "\n"
    "Testo tenuto con ![l'immagine](imgs/alpha/kept.png) qui.\n"
    "\n"
    "# 3. Da lasciare\n"
    "\n"
    "![che va lasciata](imgs/alpha/dropped.png)\n"
    "\n"
    "# 5. Un'altra parte\n"
    "\n"
    "Testo in coda.\n"
)
"""A document with two parts the rules keep and one they leave behind, an image included."""

ALPHA_KEPT = (
    "# 1. La detrazione\n"
    "\n"
    "Testo tenuto con ![l'immagine](imgs/alpha/kept.png) qui.\n"
    "\n"
    "# 5. Un'altra parte\n"
    "\n"
    "Testo in coda.\n"
)
"""What is left of `ALPHA`: the two parts the rules keep, nothing else."""

BETA = "# Beta\n\nTesto del documento escluso con ![un'immagine](imgs/beta/tenuta.png).\n"
"""A document the rules exclude as a whole, the image it references included."""

GAMMA = "# Gamma\r\n\r\n#\r\n\r\nTesto del documento senza regole.\r\n"
"""A document with no rules, CRLF endings and an empty heading the normalization rewrites."""

GAMMA_KEPT = "# Gamma\r\n\r\n\r\n\r\nTesto del documento senza regole.\r\n"
"""`GAMMA` with the empty heading rewritten: the line endings are the ones it came with."""

DELTA = (
    "# Delta\n"
    "\n"
    "Testo con ![mancante](imgs/delta/mancante.png).\n"
    "\n"
    "# 7. Un'altra parte\n"
    "\n"
    "Testo in coda.\n"
)
"""A document with an image that is not in the source folder and a rule that matches nothing."""

DELTA_KEPT = "# Delta\n\nTesto con ![mancante](imgs/delta/mancante.png).\n"
"""What is left of `DELTA`: the part the rule keeps, with the image that is missing."""

EXCLUDED = "decisione 01/12/2026: fuori base"
"""The reason `BETA` is left out of the copy."""

EPSILON = "# Epsilon\n\nTesto di un'altra cartella con ![un'immagine](imgs/epsilon/kept.png).\n"
"""A document that comes from one of the folders added to the source one, its image included."""

SCOPE = f"""\
documents:
  alpha.md:
    keep:
      - ref: "tiene il capitolo 1"
        heading: ["1."]
      - ref: "tiene il capitolo 5"
        heading: ["5."]
    drop:
      - ref: "lascia il capitolo 3"
        heading: ["3."]
  beta.md:
    exclude: "{EXCLUDED}"
    noise: {{}}
  delta.md:
    keep:
      - ref: "tiene Delta"
        heading: ["Delta"]
      - ref: "nessuna parte"
        heading: ["9."]
"""
"""The rules of the documents the source folder holds."""


def write_document(path: Path, content: bytes) -> None:
    """Write `content` into `path` as the bytes it is made of, creating the parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def written_files(folder: Path) -> list[str]:
    """The files `folder` holds, as paths relative to it, in alphabetical order."""
    return sorted(
        path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
    )


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """The source folder with three documents, three images and the file of the rules."""
    root = tmp_path / "src"
    write_document(root / "alpha.md", ALPHA.encode("utf-8"))
    write_document(root / "beta.md", BETA.encode("utf-8"))
    write_document(root / "gamma.md", GAMMA.encode("utf-8"))
    write_document(root / "imgs" / "alpha" / "kept.png", PNG)
    write_document(root / "imgs" / "alpha" / "dropped.png", JPEG)
    write_document(root / "imgs" / "beta" / "tenuta.png", PNG)
    (tmp_path / "kb_scope.yaml").write_text(SCOPE, encoding="utf-8")
    return root


def test_kb_prepare_end_to_end(source: Path, tmp_path: Path):
    target = tmp_path / "target"

    report = prepare_knowledge_base(source, target, load_scope(tmp_path / "kb_scope.yaml"))

    assert written_files(target) == ["alpha.md", "gamma.md", "imgs/alpha/kept.png"]
    assert (target / "alpha.md").read_bytes() == ALPHA_KEPT.encode("utf-8")
    assert (target / "gamma.md").read_bytes() == GAMMA_KEPT.encode("utf-8")
    assert (target / "imgs" / "alpha" / "kept.png").read_bytes() == PNG
    assert report == PrepareReport(
        documents=[
            DocumentReport(
                name="alpha.md",
                tokens_before=65,
                tokens_after=43,
                changes={},
                kept=[
                    Part(("1. La detrazione",), 1, 3, "tiene il capitolo 1"),
                    Part(("5. Un'altra parte",), 9, 11, "tiene il capitolo 5"),
                ],
                dropped=[Part(("3. Da lasciare",), 5, 7, "lascia il capitolo 3")],
                unmatched_rules=[],
                images=["imgs/alpha/kept.png"],
                blocking=[],
                warnings=[],
            ),
            DocumentReport(
                name="gamma.md",
                tokens_before=13,
                tokens_after=11,
                changes={"EMPTY_HEADING_TO_PARAGRAPH": 1},
                kept=[Part(("Gamma",), 1, 5, "whole")],
                dropped=[],
                unmatched_rules=[],
                images=[],
                blocking=[],
                warnings=[],
            ),
        ],
        excluded={"beta.md": EXCLUDED},
        without_rules=["gamma.md"],
        missing_images=[],
    )
    assert report.ok is True


def test_kb_prepare_is_reproducible(source: Path, tmp_path: Path):
    target = tmp_path / "target"
    write_document(target / "old.md", b"Quello che c'era prima.\n")
    write_document(target / "imgs" / "old" / "x.png", PNG)
    write_document(target / "keep.txt", b"non si tocca\n")
    scopes = load_scope(tmp_path / "kb_scope.yaml")

    first = prepare_knowledge_base(source, target, scopes)
    written = {name: (target / name).read_bytes() for name in written_files(target)}
    report_path = tmp_path / "report.md"
    write_report(first, report_path)
    first_report = report_path.read_bytes()

    second = prepare_knowledge_base(source, target, scopes)
    write_report(second, report_path)

    assert written_files(target) == ["alpha.md", "gamma.md", "imgs/alpha/kept.png", "keep.txt"]
    assert {name: (target / name).read_bytes() for name in written} == written
    assert report_path.read_bytes() == first_report
    assert second == first


def test_kb_prepare_keeps_line_endings(source: Path, tmp_path: Path):
    target = tmp_path / "target"

    prepare_knowledge_base(source, target, load_scope(tmp_path / "kb_scope.yaml"))

    assert (target / "gamma.md").read_bytes() == GAMMA_KEPT.encode("utf-8")
    assert b"\r\n" in (target / "gamma.md").read_bytes()
    assert b"\r\n" not in (target / "alpha.md").read_bytes()


def test_kb_prepare_reports_missing_image_and_unmatched_rule(source: Path, tmp_path: Path):
    write_document(source / "delta.md", DELTA.encode("utf-8"))
    target = tmp_path / "target"

    report = prepare_knowledge_base(source, target, load_scope(tmp_path / "kb_scope.yaml"))

    assert [document.name for document in report.documents] == ["alpha.md", "delta.md", "gamma.md"]
    delta = report.documents[1]
    assert (target / "delta.md").read_text(encoding="utf-8") == DELTA_KEPT
    assert delta.kept == [Part(("Delta",), 1, 3, "tiene Delta")]
    assert delta.dropped == [Part(("7. Un'altra parte",), 5, 7, "not_selected")]
    assert delta.unmatched_rules == [Rule("keep", "nessuna parte", ("9.",), None, None, None)]
    assert delta.images == ["imgs/delta/mancante.png"]
    assert delta.blocking == [Issue("MISSING_IMAGE", 3, "imgs/delta/mancante.png")]
    assert report.missing_images == ["imgs/delta/mancante.png"]
    assert report.ok is False


def test_kb_prepare_report_says_what_it_did(source: Path, tmp_path: Path):
    report = prepare_knowledge_base(
        source, tmp_path / "target", load_scope(tmp_path / "kb_scope.yaml")
    )

    write_report(report, tmp_path / "report.md")

    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Documenti scritti: 2." in text
    assert f"Esclusi: 1 (beta.md: {EXCLUDED})." in text
    assert "Token: 78 → 54." in text
    assert "Immagini: 1." in text
    assert "Immagini mancanti: 0." in text
    assert "Problemi bloccanti: 0." in text
    assert "Regole senza corrispondenza: 0." in text
    assert (
        "| Documento | Token prima | Token dopo | Normalizzazione | Parti tenute | Avvisi |" in text
    )
    assert "| alpha.md | 65 | 43 | — | 2 | 0 |" in text
    assert "| gamma.md | 13 | 11 | EMPTY_HEADING_TO_PARAGRAPH: 1 | 1 | 0 |" in text
    assert "- righe 1–3 · 1. La detrazione · tiene il capitolo 1" in text
    assert "- righe 9–11 · 5. Un'altra parte · tiene il capitolo 5" in text
    assert "- righe 5–7 · 3. Da lasciare · lascia il capitolo 3" in text
    assert "- righe 1–5 · Gamma · whole" in text


def test_kb_prepare_reads_added_folders(source: Path, tmp_path: Path):
    added = tmp_path / "added"
    write_document(added / "epsilon.md", EPSILON.encode("utf-8"))
    write_document(added / "imgs" / "epsilon" / "kept.png", JPEG)
    target = tmp_path / "target"

    report = prepare_knowledge_base(source, target, load_scope(tmp_path / "kb_scope.yaml"), [added])

    assert written_files(target) == [
        "alpha.md",
        "epsilon.md",
        "gamma.md",
        "imgs/alpha/kept.png",
        "imgs/epsilon/kept.png",
    ]
    assert (target / "epsilon.md").read_bytes() == EPSILON.encode("utf-8")
    assert (target / "imgs" / "epsilon" / "kept.png").read_bytes() == JPEG
    assert [document.name for document in report.documents] == [
        "alpha.md",
        "epsilon.md",
        "gamma.md",
    ]
    assert report.without_rules == ["epsilon.md", "gamma.md"]
    assert report.missing_images == []
    assert report.ok is True


def test_kb_prepare_rejects_a_name_in_two_folders(source: Path, tmp_path: Path):
    added = tmp_path / "added"
    write_document(added / "alpha.md", EPSILON.encode("utf-8"))
    target = tmp_path / "target"
    write_document(target / "keep.txt", b"non si tocca\n")

    with pytest.raises(ValueError, match="alpha.md"):
        prepare_knowledge_base(source, target, load_scope(tmp_path / "kb_scope.yaml"), [added])

    assert written_files(target) == ["keep.txt"]


STRUCTURE_DOCUMENT = "# Eta\n\nArt. 10\n\nTesto con l0 kW in linea.\n"
"""A document whose line 3 becomes a heading and whose line 5 has the text the OCR read wrong."""

STRUCTURE_KEPT = "# Eta\n\n## Art. 10\n\nTesto con 10 kW in linea.\n"
"""`STRUCTURE_DOCUMENT` with the heading made and the text corrected, nothing taken away."""

STRUCTURE_SCOPE = """\
documents:
  eta.md:
    keep:
      - ref: "tiene Eta"
        heading: ["Eta"]
    levels:
      - {line: 3, text: "Art. 10", level: 2, ref: "struttura: articolo 10"}
    corrections:
      - {line: 5, before: "l0 kW", after: "10 kW", ref: "PDF p. 3"}
"""
"""The rules of `eta.md`: the heading it is given, the text it corrects and the part it keeps."""

UNMATCHED_SCOPE = """\
documents:
  eta.md:
    corrections:
      - {line: 99, before: "l0 kW", after: "10 kW", ref: "PDF p. 9"}
"""
"""The rules of a document with a correction the line it names does not have."""


def structure_source(tmp_path: Path, scope: str) -> Path:
    """The source folder with the one document these structure tests are written for."""
    root = tmp_path / "src"
    write_document(root / "eta.md", STRUCTURE_DOCUMENT.encode("utf-8"))
    (tmp_path / "kb_scope.yaml").write_text(scope, encoding="utf-8")
    return root


def test_kb_prepare_applies_the_structure_rules_before_the_selection(tmp_path: Path):
    root = structure_source(tmp_path, STRUCTURE_SCOPE)
    target = tmp_path / "target"

    report = prepare_knowledge_base(root, target, load_scope(tmp_path / "kb_scope.yaml"))
    write_report(report, tmp_path / "report.md")

    assert (target / "eta.md").read_text(encoding="utf-8") == STRUCTURE_KEPT
    assert report.documents[0].kept == [Part(("Eta",), 1, 5, "tiene Eta")]
    assert report.documents[0].dropped == []
    assert report.documents[0].structure == [
        StructureChange(LEVEL, 3, "Art. 10", "## Art. 10", "struttura: articolo 10"),
        StructureChange(
            CORRECTION, 5, "Testo con l0 kW in linea.", "Testo con 10 kW in linea.", "PDF p. 3"
        ),
    ]
    assert report.documents[0].unmatched_rules == []
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "### Struttura" in text
    assert "- riga 3 · LIVELLO · «Art. 10» → «## Art. 10» · struttura: articolo 10" in text
    assert (
        "- riga 5 · CORREZIONE · «Testo con l0 kW in linea.» → «Testo con 10 kW in linea.»"
        " · PDF p. 3" in text
    )
    assert report.ok is True


def test_kb_prepare_reports_a_structure_rule_that_matched_nothing(tmp_path: Path):
    root = structure_source(tmp_path, UNMATCHED_SCOPE)
    target = tmp_path / "target"

    report = prepare_knowledge_base(root, target, load_scope(tmp_path / "kb_scope.yaml"))
    write_report(report, tmp_path / "report.md")

    assert (target / "eta.md").read_text(encoding="utf-8") == STRUCTURE_DOCUMENT
    assert report.documents[0].structure == []
    assert report.documents[0].unmatched_rules == [Correction("PDF p. 9", 99, "l0 kW", "10 kW")]
    assert report.ok is False
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "### Struttura\n\n- nessuna" in text
    assert "- CORREZIONE · riga 99 · PDF p. 9" in text
    assert "Regole senza corrispondenza: 1." in text


ZETA = "Testo droppato.\n\nTesto con ![un'immagine](imgs/zeta/tenuta.png) qui.\n\nTesto tenuto.\n"
"""A document whose title is added at the top, with an image on a line that moves down."""

ZETA_SCOPE = """\
documents:
  zeta.md:
    title:
      add: "Zeta"
      ref: "PDF p. 1"
    keep:
      - ref: "tiene il blocco con l'immagine"
        range:
          from: "Testo con ![un'immagine](imgs/zeta/tenuta.png) qui."
          to: "Testo tenuto."
"""
"""The rules of `zeta.md`: the title it is given and the only block it keeps."""

THETA = "# Theta\n\nTesto semplice.\n"
"""A document with nothing to report: no rule fired on it and it has no images."""


def zeta_source(tmp_path: Path) -> Path:
    """The source folder with the one document the added title test is written for."""
    root = tmp_path / "src"
    write_document(root / "zeta.md", ZETA.encode("utf-8"))
    write_document(root / "imgs" / "zeta" / "tenuta.png", PNG)
    (tmp_path / "kb_scope.yaml").write_text(ZETA_SCOPE, encoding="utf-8")
    return root


def test_kb_prepare_lists_a_normalization_change_inside_a_kept_part(source: Path, tmp_path: Path):
    report = prepare_knowledge_base(
        source, tmp_path / "target", load_scope(tmp_path / "kb_scope.yaml")
    )
    write_report(report, tmp_path / "report.md")

    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert (
        "### Normalizzazione e immagini\n\n- riga 3 · EMPTY_HEADING_TO_PARAGRAPH · tenuta" in text
    )


def test_kb_prepare_lists_the_images_of_the_original(source: Path, tmp_path: Path):
    report = prepare_knowledge_base(
        source, tmp_path / "target", load_scope(tmp_path / "kb_scope.yaml")
    )
    write_report(report, tmp_path / "report.md")

    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "- riga 3 · IMMAGINE imgs/alpha/kept.png · tenuta" in text
    assert "- riga 7 · IMMAGINE imgs/alpha/dropped.png · scartata" in text


def test_kb_prepare_maps_the_lines_through_an_added_title(tmp_path: Path):
    root = zeta_source(tmp_path)
    target = tmp_path / "target"

    report = prepare_knowledge_base(root, target, load_scope(tmp_path / "kb_scope.yaml"))
    write_report(report, tmp_path / "report.md")

    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "- righe 5–5 · Zeta · tiene il blocco con l'immagine" in text
    assert "- riga 3 · IMMAGINE imgs/zeta/tenuta.png · tenuta" in text


def test_kb_prepare_says_nessuna_when_there_is_nothing(source: Path, tmp_path: Path):
    write_document(source / "theta.md", THETA.encode("utf-8"))
    report = prepare_knowledge_base(
        source, tmp_path / "target", load_scope(tmp_path / "kb_scope.yaml")
    )
    write_report(report, tmp_path / "report.md")

    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "## theta.md" in text
    assert "### Normalizzazione e immagini\n\n- nessuna" in text


REWRITE_KEPT = "# Eta\n\n## Art. 10\n\nTesto con l0 kW in linea.\n"
"""`STRUCTURE_DOCUMENT` with line 3 written back as a heading, the words of the file it has."""

REWRITE_SCOPE = """\
documents:
  eta.md:
    keep:
      - ref: "tiene Eta"
        heading: ["Eta"]
    rewrites:
      - {start: 3, end: 3, file: "blocco.md", ref: "struttura: articolo 10"}
"""
"""The rules of `eta.md`: the block of line 3 written back from the file it names, and the keep."""


def test_kb_prepare_writes_a_block_a_rewrite_wrote_back(tmp_path: Path):
    """A block written back by hand goes into the copy, and the report writes it as a rewrite."""
    root = structure_source(tmp_path, REWRITE_SCOPE)
    write_document(tmp_path / "rewrites" / "blocco.md", b"## Art. 10\n")
    target = tmp_path / "target"

    report = prepare_knowledge_base(root, target, load_scope(tmp_path / "kb_scope.yaml"))
    write_report(report, tmp_path / "report.md")

    assert (target / "eta.md").read_text(encoding="utf-8") == REWRITE_KEPT
    assert report.documents[0].structure == [
        StructureChange(REWRITE, 3, "righe 3-3", "1 righe", "struttura: articolo 10")
    ]
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "- riga 3 · RISCRITTURA · «righe 3-3» → «1 righe» · struttura: articolo 10" in text
    assert report.ok is True


REWRITE_DIFFERS = "Art. 10\n\nTesto con 10 kW in linea.\n"
"""The block of lines 3 to 5 written by hand, with one word the document does not have."""

REWRITE_DIFFERS_SCOPE = """\
documents:
  eta.md:
    keep:
      - ref: "tiene Eta"
        heading: ["Eta"]
    rewrites:
      - {start: 3, end: 5, file: "diversa.md", ref: "struttura: articolo 10"}
"""
"""The rules of `eta.md`: a rewrite whose words differ from its block, with no difference listed."""


def test_kb_prepare_reports_a_rewrite_that_matched_nothing(tmp_path: Path):
    """A rewrite whose words are not the words of its block matches nothing and is reported."""
    root = structure_source(tmp_path, REWRITE_DIFFERS_SCOPE)
    write_document(tmp_path / "rewrites" / "diversa.md", REWRITE_DIFFERS.encode("utf-8"))
    target = tmp_path / "target"

    report = prepare_knowledge_base(root, target, load_scope(tmp_path / "kb_scope.yaml"))
    write_report(report, tmp_path / "report.md")

    assert (target / "eta.md").read_text(encoding="utf-8") == STRUCTURE_DOCUMENT
    assert report.documents[0].structure == []
    assert report.documents[0].unmatched_rules == [
        Rewrite("struttura: articolo 10", 3, 5, REWRITE_DIFFERS)
    ]
    assert report.ok is False
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "### Struttura\n\n- nessuna" in text
    assert "- RISCRITTURA · righe 3-5 · struttura: articolo 10" in text
    assert "Regole senza corrispondenza: 1." in text

"""The reference sources document: the rows of its area tables and the number of each document.

The oracle is the shape of the document: one table per area, eight columns, one row per source,
and cells that keep the Markdown they are written with. The tables of the other sections describe
documents that are not sources yet and are not read, even when they have the same columns.
"""

import os
from pathlib import Path

import pytest
import yaml

from services.assistant.kb.reference import ReferenceRow, document_number, parse_reference

HEADER = (
    "| n. | Documento | URL ufficiale | Parti da indicizzare | Requisiti "
    "| Stato al 29/11/2026 | Licenza/riuso | Scadenza o revisione del chunk |\n"
    "|---|---|---|---|---|---|---|---|\n"
)
"""The header the reference document puts on top of every area table."""

KEYS = (
    "file",
    "number",
    "area",
    "title",
    "url",
    "parts_to_index",
    "requirements",
    "status",
    "licence",
    "review",
)
"""The keys every entry of the source metadata has, in the order they are written."""

NOTE = "note"
"""The optional last key: what the assistant says along with the document, decided per source."""

NOTED = {
    "05_ARERA-Del-213-2025-R-efr_cessazione-SSP.md",
    "15_DD-MASE-124-2025_Regolamento-REN-2025.md",
    "16_GSE_pagina-Reddito-Energetico.md",
    "17a_ARERA_pagina-Bonus-sociale.md",
    "17b_ARERA-Del-2-2026-R-com_soglia-ISEE-bonus.md",
    "22d_mappa-cabine-primarie.md",
    "22e_dati-e-informazioni-sulle-cer.md",
    "23a_LR-Campania-38-2020.md",
    "23b_LR-Campania-38-2020_testo-coordinato.md",
}
"""The documents that carry a note, as the reference sources document asks."""

TEXT_KEYS = (
    "file",
    "title",
    "url",
    "parts_to_index",
    "requirements",
    "status",
    "licence",
    "review",
)
"""The keys that hold text: `number` is the only one that holds a number."""

SOURCES = Path(__file__).parents[5] / "knowledge_base" / "kb_sources.yaml"
"""The file the source metadata of the knowledge base documents are written in."""


def load_sources() -> list[dict]:
    """The entries of `SOURCES`, as the YAML file writes them."""
    with SOURCES.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)["documents"]


def test_parse_reference_reads_all_areas():
    reference = (
        "### Area A — Installare un impianto (RF_AI_2)\n"
        "\n" + HEADER + "| 1 | **Decreto uno** | [decreto uno](https://example.gov/uno) "
        "| art. 1 (ambito); art. 2 | RF_AI_2 | In vigore | Normattiva | Stabile |\n"
        "| 2 | Decreto due | https://example.gov/due | articolato | RF_AI_2, RNF_AF_4 "
        "| In vigore dal 30/12/2024 | Atto ufficiale | A ogni modifica |\n"
        "\n"
        "### Area B — Vendere l'energia (RF_AI_2)\n"
        "\n"
        + HEADER
        + "| 3 | Delibera tre | https://example.gov/tre | solo il dispositivo | RF_AI_2 "
        "| In vigore | Atto ufficiale / ARERA | Controllo annuale |\n"
        "\n"
        "## Una tabella che sta fuori dalle aree\n"
        "\n" + HEADER + "| 29 | Documento interno | https://example.gov/interno | tutto | RF_AI_6 "
        "| Da scrivere | nessuna | alla scrittura |\n"
    )

    assert parse_reference(reference) == [
        ReferenceRow(
            number=1,
            area="A",
            title="**Decreto uno**",
            url="[decreto uno](https://example.gov/uno)",
            parts_to_index="art. 1 (ambito); art. 2",
            requirements="RF_AI_2",
            status="In vigore",
            licence="Normattiva",
            review="Stabile",
        ),
        ReferenceRow(
            number=2,
            area="A",
            title="Decreto due",
            url="https://example.gov/due",
            parts_to_index="articolato",
            requirements="RF_AI_2, RNF_AF_4",
            status="In vigore dal 30/12/2024",
            licence="Atto ufficiale",
            review="A ogni modifica",
        ),
        ReferenceRow(
            number=3,
            area="B",
            title="Delibera tre",
            url="https://example.gov/tre",
            parts_to_index="solo il dispositivo",
            requirements="RF_AI_2",
            status="In vigore",
            licence="Atto ufficiale / ARERA",
            review="Controllo annuale",
        ),
    ]


def test_parse_reference_keeps_parts_to_index_text():
    parts = (
        "art. 1 (ambito, accumuli inclusi); **art. 7** (attività libera, cc. 2, 4-6); "
        "l'art. 14 c. 9 ([dettaglio](https://example.gov/uno))"
    )
    reference = (
        "### Area A — Installare un impianto (RF_AI_2)\n"
        "\n"
        + HEADER
        + f"| 1 | Decreto uno | https://example.gov/uno | {parts} | RF_AI_2 | In vigore "
        "| Normattiva | Stabile |\n"
    )

    rows = parse_reference(reference)

    assert len(rows) == 1
    assert rows[0].parts_to_index == parts


def test_document_number_reads_the_leading_number():
    assert document_number("01_DLgs-190-2024_TU-FER_testo-vigente-Normattiva.md") == 1
    assert document_number("17a_ARERA_pagina-Bonus-sociale.md") == 17
    assert document_number("17b_ARERA-Del-2-2026-R-com_soglia-ISEE-bonus.md") == 17
    with pytest.raises(ValueError):
        document_number("scheda-contatti.md")


def test_kb_sources_yaml_is_valid():
    documents = load_sources()

    assert len(documents) == 37
    assert len({document["file"] for document in documents}) == 37
    for document in documents:
        noted = document["file"] in NOTED
        assert tuple(document) == (KEYS + (NOTE,) if noted else KEYS)
        if noted:
            assert isinstance(document[NOTE], str) and document[NOTE]
        assert isinstance(document["number"], int)
        assert document["area"] in list("ABCDEFG")
        for key in TEXT_KEYS:
            assert isinstance(document[key], str) and document[key]
        assert document["number"] == document_number(document["file"])


def test_every_kb_document_has_a_source_row():
    source_dir = os.environ.get("KB_SOURCE_DIR")
    if not source_dir or not Path(source_dir).is_dir():
        pytest.skip("KB_SOURCE_DIR not set: original documents not available")
    added_dir = os.environ.get("KB_ADDED_SOURCE_DIR")
    if not added_dir or not Path(added_dir).is_dir():
        pytest.skip("KB_ADDED_SOURCE_DIR not set: added documents not available")

    documents = load_sources()
    files = sorted(
        path.name
        for folder in (source_dir, added_dir)
        for path in (Path(folder) / "ingestion").glob("*.md")
    )
    assert sorted(document["file"] for document in documents) == files

    reference = Path(source_dir, "fonti", "Knowledge base Assistente BrightSide.md")
    rows = {row.number: row for row in parse_reference(reference.read_text(encoding="utf-8"))}
    for document in documents:
        row = rows[document["number"]]
        assert document["area"] == row.area
        assert document["parts_to_index"] == row.parts_to_index

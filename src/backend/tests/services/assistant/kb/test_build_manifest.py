"""The manifest built from the sources file and from the folder of the documents.

The tests build the tree from small lists of sources: the root, the seven sets in their order, the
documents under the set their source says, in the order of their file names, with the title and the
metadata the sources have. What the manifest written before already has is kept for the nodes that
are still there, the id, the description and where it comes from; everything else is written again.
"""

from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from services.assistant.kb.manifest import (
    ROOT_TITLE,
    SETS,
    ManifestError,
    build_manifest,
    check_manifest,
)

AREAS = ("A", "B", "C", "D", "E", "F", "G")
"""The letters of the seven sets, in the order the manifest writes them."""

KNOWLEDGE_BASE = Path(__file__).parents[5] / "knowledge_base"
"""The folder of the knowledge base files of the repository."""


def source(area: str, name: str, **extra) -> dict:
    """One document of the sources file, with the keys the real file writes and the ones given."""
    document = {
        "file": name,
        "number": 1,
        "area": area,
        "title": f"Title of {name}",
        "url": "https://example.it",
        "parts_to_index": "everything",
        "requirements": "RF_AI_2",
        "status": "In force",
        "licence": "Official act",
        "review": "Stable",
    }
    document.update(extra)
    return document


def sources(**by_area: str) -> list[dict]:
    """One source for every set, so that no set is left without a document of its own.

    Args:
        **by_area: The file name of the document of a set, the set spelled with its letter in
            lowercase; the sets that are not named get a file named after themselves.

    Returns:
        list[dict]: The sources of the seven sets, in the order the sets are written.
    """
    return [
        source(letter, by_area.get(letter.lower(), f"{letter.lower()}_default.md"))
        for letter in AREAS
    ]


def names(documents: list[dict]) -> list[str]:
    """The names of the files of the knowledge base the manifest has to have a document for.

    Args:
        documents: The sources that have a file in the knowledge base.

    Returns:
        list[str]: The names, in the order the folder lists them.
    """
    return sorted(document["file"] for document in documents)


def test_build_manifest_assigns_documents_to_sets() -> None:
    manifest = build_manifest(sources(), names(sources()))

    assert [node.kind for node in manifest.nodes] == ["root"] + ["set", "document"] * 7
    assert manifest.node("root").title == ROOT_TITLE
    assert manifest.node("root").metadata == {}
    assert manifest.node("root").file is None
    for letter, segment, title in SETS:
        assert manifest.node(f"root.{segment}").title == title
        assert manifest.node(f"root.{segment}").metadata == {"area": letter}
        assert [node.path for node in manifest.children(f"root.{segment}")] == [
            f"root.{segment}.d_{letter.lower()}"
        ]
        assert [node.file for node in manifest.children(f"root.{segment}")] == [
            f"{letter.lower()}_default.md"
        ]


def test_build_manifest_orders_sets_and_documents() -> None:
    documents = sources(a="02_beta.md")
    documents.append(source("A", "10_alpha.md"))

    manifest = build_manifest(documents, names(documents))

    assert [node.path for node in manifest.nodes] == [
        "root",
        "root.a_installare",
        "root.a_installare.d_02",
        "root.a_installare.d_10",
        "root.b_vendere",
        "root.b_vendere.d_b",
        "root.c_detrazioni",
        "root.c_detrazioni.d_c",
        "root.d_isee_basso",
        "root.d_isee_basso.d_d",
        "root.e_cer",
        "root.e_cer.d_e",
        "root.f_campania",
        "root.f_campania.d_f",
        "root.g_bolletta",
        "root.g_bolletta.d_g",
    ]


def test_build_manifest_document_path_uses_file_prefix() -> None:
    manifest = build_manifest(
        sources(a="17a_ARERA_Decree.md", b="01_DLgs_Decree.md"),
        names(sources(a="17a_ARERA_Decree.md", b="01_DLgs_Decree.md")),
    )

    assert manifest.node("root.a_installare.d_17a").file == "17a_ARERA_Decree.md"
    assert manifest.node("root.b_vendere.d_01").file == "01_DLgs_Decree.md"


def test_build_manifest_copies_source_title_and_metadata() -> None:
    documents = sources(a="07_alpha.md")
    documents[0].update(
        number=77,
        title="**Decree one**",
        url="https://example.it/one",
        parts_to_index="article 1",
        requirements="RF_AI_2, RNF_AF_4",
        status="In force",
        licence="Normattiva",
        review="Stable",
        note="A note of the sources file.",
    )

    manifest = build_manifest(documents, names(documents))

    node = manifest.node("root.a_installare.d_07")
    assert node.title == "**Decree one**"
    assert node.file == "07_alpha.md"
    assert list(node.metadata) == [
        "number",
        "area",
        "url",
        "parts_to_index",
        "requirements",
        "status",
        "licence",
        "review",
        "note",
    ]
    assert node.metadata["number"] == "07"
    assert node.metadata["note"] == "A note of the sources file."
    assert "note" not in manifest.node("root.b_vendere.d_b").metadata
    assert manifest.node("root.b_vendere.d_b").metadata["number"] == "b"


def test_build_manifest_ignores_sources_without_file() -> None:
    documents = sources()
    documents.append(source("G", "25b_missing.md"))

    manifest = build_manifest(documents, names(sources()))

    assert [node.file for node in manifest.documents()] == names(sources())
    assert "25b_missing.md" not in [node.file for node in manifest.documents()]


def test_build_manifest_rejects_file_without_source() -> None:
    with pytest.raises(ManifestError, match="99_stray.md"):
        build_manifest(sources(), [*names(sources()), "99_stray.md"])


def test_build_manifest_rejects_empty_set() -> None:
    documents = [document for document in sources() if document["area"] != "G"]

    with pytest.raises(ManifestError, match="root.g_bolletta: a set has no documents"):
        build_manifest(documents, names(documents))


def test_build_manifest_keeps_existing_ids() -> None:
    first = build_manifest(sources(), names(sources()))

    second = build_manifest(sources(), names(sources()), previous=first)

    assert {node.path: node.id for node in second.nodes} == {
        node.path: node.id for node in first.nodes
    }


def test_build_manifest_keeps_descriptions_of_previous() -> None:
    documents = sources(a="07_alpha.md")
    previous = build_manifest(documents, names(documents))
    written = replace(
        previous,
        nodes=tuple(
            replace(node, description="Written by hand.", description_origin="manual")
            for node in previous.nodes
        ),
    )
    documents[0]["title"] = "The title the sources changed"

    manifest = build_manifest(documents, names(documents), previous=written)

    node = manifest.node("root.a_installare.d_07")
    assert node.id == previous.node("root.a_installare.d_07").id
    assert node.description == "Written by hand."
    assert node.description_origin == "manual"
    assert node.title == "The title the sources changed"
    assert manifest.node("root.a_installare") == written.node("root.a_installare")


def test_build_manifest_new_nodes_get_new_ids_and_no_description() -> None:
    documents = sources(a="07_alpha.md")
    previous = build_manifest(documents, names(documents))
    documents.append(source("A", "08_beta.md"))

    manifest = build_manifest(documents, names(documents), previous=previous)

    kept = {node.path: node.id for node in previous.nodes}
    new = [node for node in manifest.nodes if node.path not in kept]
    assert [node.path for node in new] == ["root.a_installare.d_08"]
    assert all(node.description == "" and node.description_origin is None for node in new)
    assert not {node.id for node in new} & set(kept.values())
    assert all(node.id == kept[node.path] for node in manifest.nodes if node.path in kept)


def test_build_manifest_on_the_real_sources() -> None:
    documents = yaml.safe_load((KNOWLEDGE_BASE / "kb_sources.yaml").read_text(encoding="utf-8"))[
        "documents"
    ]
    files = sorted(path.name for path in (KNOWLEDGE_BASE / "kb").glob("*.md"))

    manifest = build_manifest(documents, files)

    assert len(manifest.nodes) == 44
    assert len(manifest.children("root")) == 7
    assert len(manifest.documents()) == 36
    assert check_manifest(manifest, files) == []
    assert build_manifest(documents, files, previous=manifest) == manifest

"""The manifest of the knowledge base: the root, the sets under it, the documents under a set.

The tests write small manifests in a temporary folder and check the rules the file follows: the
ids and the paths unique, one root with the sets under it and the documents under a set, a set
that has at least one document, one file per document and every file of the knowledge base in
exactly one of them, a title everywhere and a description that says where it comes from. Every
problem found is reported at once, one per line.
"""

import uuid
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from services.assistant.kb.manifest import (
    Manifest,
    ManifestError,
    Node,
    check_manifest,
    dump_manifest,
    load_manifest,
)

ID_ROOT = uuid.UUID("0f4c1d2e-3b5a-4c6d-8e9f-0123456789ab")
"""The id of the root node of the manifests the tests write."""

ID_SET_A = uuid.UUID("1f4c1d2e-3b5a-4c6d-8e9f-0123456789ab")
"""The id of the first set."""

ID_DOC_01 = uuid.UUID("3f4c1d2e-3b5a-4c6d-8e9f-0123456789ab")
"""The id of the document under the first set, the one `VALID_YAML` writes."""

ID_DOC_02 = uuid.UUID("4f4c1d2e-3b5a-4c6d-8e9f-0123456789ab")
"""The id of the second document of the first set."""

ID_SET_B = uuid.UUID("5f4c1d2e-3b5a-4c6d-8e9f-0123456789ab")
"""The id of the second set."""

ID_DOC_03 = uuid.UUID("6f4c1d2e-3b5a-4c6d-8e9f-0123456789ab")
"""The id of the document of the second set."""


def node(kind: str, path: str, **fields) -> Node:
    """One node of a test manifest, with an id made from its path when it has none."""
    fields.setdefault("id", uuid.uuid5(uuid.NAMESPACE_DNS, path))
    fields.setdefault("title", f"title of {path}")
    fields.setdefault("description", "")
    fields.setdefault("description_origin", None)
    fields.setdefault("metadata", {})
    fields.setdefault("file", None)
    return Node(kind=kind, path=path, **fields)


def manifest(*nodes: Node) -> Manifest:
    """The manifest made of these nodes, in the order they are given."""
    return Manifest(nodes=tuple(nodes))


def tree(*extra: Node) -> Manifest:
    """`BASE` with the nodes given appended at the end."""
    return manifest(*BASE.nodes, *extra)


def changed(target: Node, **fields) -> Manifest:
    """`BASE` with one node changed and everything else left as it is."""
    return manifest(*(replace(n, **fields) if n is target else n for n in BASE.nodes))


def only(problems: list[str], text: str) -> None:
    """Assert that the rules found the one problem they are supposed to find, and only that."""
    assert problems == [text], problems


def written(tmp_path: Path, text: str) -> Path:
    """The YAML text written into a manifest file of the temporary folder."""
    path = tmp_path / "kb_manifest.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def without_field(text: str, field: str) -> str:
    """`text` with that field taken away from every node it writes."""
    data = yaml.safe_load(text)
    for entry in data["nodes"]:
        del entry[field]
    return yaml.dump(data, allow_unicode=True, sort_keys=False)


def with_field(text: str, field: str, value: str) -> str:
    """`text` with that field of every node written as `value`, read the way YAML reads it."""
    data = yaml.safe_load(text)
    for entry in data["nodes"]:
        entry[field] = yaml.safe_load(value)
    return yaml.dump(data, allow_unicode=True, sort_keys=False)


ROOT = node("root", "root", id=ID_ROOT, title="Knowledge base")
"""The root of the manifest, the one `VALID_YAML` writes."""

SET_A = node(
    "set",
    "root.a_install",
    id=ID_SET_A,
    title="Install a system",
    metadata={"area": "A"},
)
"""The first set of the manifest, the one `VALID_YAML` writes."""

DOC_01 = node(
    "document",
    "root.a_install.d_01",
    id=ID_DOC_01,
    title="Decree one",
    description="What the decree says.",
    description_origin="approved",
    metadata={"number": "01"},
    file="01_one.md",
)
"""The document under the first set, the one `VALID_YAML` writes."""

DOC_02 = node("document", "root.a_install.d_02", id=ID_DOC_02, file="02_two.md")
"""The second document of the first set, with a description nobody wrote yet."""

SET_B = node("set", "root.b_sell", id=ID_SET_B)
"""The second set of the manifest."""

DOC_03 = node("document", "root.b_sell.d_01", id=ID_DOC_03, file="03_three.md")
"""The document of the second set."""

BASE = manifest(ROOT, SET_A, DOC_01, DOC_02, SET_B, DOC_03)
"""A manifest with no problem at all, the one most tests start from."""

KB_FILES = ["01_one.md", "02_two.md", "03_three.md"]
"""The files of the knowledge base `BASE` talks about."""

VALID_YAML = """\
version: 1
nodes:
  - id: 0f4c1d2e-3b5a-4c6d-8e9f-0123456789ab
    kind: root
    path: root
    title: Knowledge base
    description: ''
    description_origin: null
    metadata: {}
    file: null
  - id: 1f4c1d2e-3b5a-4c6d-8e9f-0123456789ab
    kind: set
    path: root.a_install
    title: Install a system
    description: ''
    description_origin: null
    metadata: {area: A}
    file: null
  - id: 3f4c1d2e-3b5a-4c6d-8e9f-0123456789ab
    kind: document
    path: root.a_install.d_01
    title: Decree one
    description: What the decree says.
    description_origin: approved
    metadata: {number: '01'}
    file: 01_one.md
"""
"""The manifest of the root, one set and one document, exactly as the file writes it."""


def test_load_manifest_reads_nodes(tmp_path: Path) -> None:
    assert load_manifest(written(tmp_path, VALID_YAML)) == manifest(ROOT, SET_A, DOC_01)


def test_manifest_rejects_duplicate_ids() -> None:
    problems = check_manifest(changed(DOC_02, id=ID_SET_B))

    only(problems, f"duplicate id {ID_SET_B}: root.a_install.d_02, root.b_sell")


def test_manifest_rejects_duplicate_paths() -> None:
    problems = check_manifest(changed(DOC_02, path="root.a_install.d_01"))

    only(problems, "duplicate path root.a_install.d_01")


def test_manifest_requires_one_root() -> None:
    only(
        check_manifest(manifest(SET_A, DOC_01, DOC_02, SET_B, DOC_03)),
        "0 root nodes, one expected",
    )

    only(check_manifest(manifest(node("root", "top"))), "top: the path of the root is root")

    problems = check_manifest(manifest(ROOT, node("root", "top"), SET_A, DOC_01))
    assert len(problems) == 2
    assert any("2 root nodes" in problem for problem in problems)
    assert any(problem.startswith("top:") for problem in problems)


def test_manifest_paths_are_nested() -> None:
    assert check_manifest(BASE, KB_FILES) == []

    only(
        check_manifest(changed(DOC_02, path="root.a_install.D_02")),
        "root.a_install.D_02: D_02 is not a path segment",
    )
    only(
        check_manifest(changed(DOC_02, path="root.a_install.d-02")),
        "root.a_install.d-02: d-02 is not a path segment",
    )
    only(
        check_manifest(
            manifest(
                ROOT,
                SET_A,
                DOC_01,
                replace(DOC_02, path="root.a_install.sub.d_02"),
                SET_B,
                DOC_03,
                node("set", "root.a_install.sub"),
            )
        ),
        "root.a_install.sub: a set hangs under the root",
    )


def test_manifest_rejects_document_under_root() -> None:
    only(
        check_manifest(changed(DOC_02, path="root.d_02")),
        "root.d_02: it does not hang under a set",
    )


def test_manifest_rejects_orphan_document() -> None:
    only(
        check_manifest(changed(DOC_02, path="root.gone.d_02")),
        "root.gone.d_02: it does not hang under a set",
    )


def test_manifest_rejects_empty_set() -> None:
    only(
        check_manifest(tree(node("set", "root.c_bonus"))),
        "root.c_bonus: a set has no documents",
    )


def test_manifest_requires_every_kb_file() -> None:
    only(
        check_manifest(BASE, [*KB_FILES, "04_four.md"]),
        "04_four.md: a file of the knowledge base is in no document",
    )


def test_manifest_rejects_unknown_kb_file() -> None:
    only(
        check_manifest(BASE, ["02_two.md", "03_three.md"]),
        "root.a_install.d_01: 01_one.md is not a file of the knowledge base",
    )
    only(
        check_manifest(manifest(ROOT, SET_A, DOC_01, SET_B, DOC_03), KB_FILES),
        "02_two.md: a file of the knowledge base is in no document",
    )


def test_manifest_rejects_file_in_two_documents() -> None:
    only(
        check_manifest(changed(DOC_02, file="01_one.md")),
        "01_one.md: the file is the file of root.a_install.d_01 and root.a_install.d_02",
    )


def test_manifest_rejects_a_document_without_a_file() -> None:
    only(
        check_manifest(changed(DOC_02, file=None)),
        "root.a_install.d_02: a document has no file",
    )
    only(
        check_manifest(changed(SET_A, file="02_two.md")),
        "root.a_install: only a document has a file",
    )


def test_manifest_description_needs_an_origin() -> None:
    only(
        check_manifest(changed(DOC_02, description="What the decree says.")),
        "root.a_install.d_02: a description with no origin",
    )


def test_manifest_pending_description_is_empty() -> None:
    only(
        check_manifest(changed(DOC_02, description_origin="generated")),
        "root.a_install.d_02: an origin with an empty description",
    )
    both = changed(DOC_02, description="Written.", description_origin="manual")
    assert check_manifest(both) == []


def test_manifest_title_is_not_empty() -> None:
    only(check_manifest(changed(SET_A, title="")), "root.a_install: the title is empty")


def test_manifest_reports_every_problem() -> None:
    problems = check_manifest(changed(DOC_02, id=ID_SET_B, title=""))

    assert len(problems) == 2
    assert problems[0].startswith("duplicate id")
    assert problems[1] == "root.a_install.d_02: the title is empty"


@pytest.mark.parametrize(
    "text",
    ["version: 1\nnodes: [this is not closed\n", "version: 1\n", "version: 2\nnodes: []\n"],
)
def test_manifest_rejects_bad_yaml_and_version(tmp_path: Path, text: str) -> None:
    with pytest.raises(ManifestError):
        load_manifest(written(tmp_path, text))


@pytest.mark.parametrize(
    "field",
    ["id", "kind", "path", "title", "description", "description_origin", "metadata", "file"],
)
def test_manifest_rejects_a_missing_field(tmp_path: Path, field: str) -> None:
    with pytest.raises(ManifestError, match=f"{field} is missing"):
        load_manifest(written(tmp_path, without_field(VALID_YAML, field)))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "not-a-uuid"),
        ("kind", "page"),
        ("path", "3"),
        ("title", "null"),
        ("description", "3"),
        ("description_origin", "copied"),
        ("metadata", "[]"),
    ],
)
def test_manifest_rejects_a_field_of_the_wrong_type(tmp_path: Path, field: str, value: str) -> None:
    with pytest.raises(ManifestError, match=field):
        load_manifest(written(tmp_path, with_field(VALID_YAML, field, value)))


def test_dump_and_load_round_trip(tmp_path: Path) -> None:
    path = written(tmp_path, VALID_YAML)

    dump_manifest(load_manifest(path), tmp_path / "again.yaml")

    assert load_manifest(tmp_path / "again.yaml") == manifest(ROOT, SET_A, DOC_01)
    assert (tmp_path / "again.yaml").read_text(encoding="utf-8") == VALID_YAML


def test_dump_is_stable(tmp_path: Path) -> None:
    first = tmp_path / "first.yaml"
    second = tmp_path / "second.yaml"

    dump_manifest(BASE, first)
    dump_manifest(BASE, second)

    assert first.read_bytes() == second.read_bytes()
    assert first.read_text(encoding="utf-8").startswith("version: 1\nnodes:\n")


def test_node_children_and_documents() -> None:
    assert BASE.node("root") is ROOT
    assert BASE.children("root") == [SET_A, SET_B]
    assert BASE.children("root.a_install") == [DOC_01, DOC_02]
    assert BASE.children("root.b_sell") == [DOC_03]
    assert BASE.children("root.a_install.d_01") == []
    assert BASE.documents() == [DOC_01, DOC_02, DOC_03]
    with pytest.raises(KeyError):
        BASE.node("root.b_sell.d_02")


def test_kb_dir_defaults_to_the_folder_next_to_the_manifest(tmp_path: Path) -> None:
    folder = tmp_path / "kb"
    folder.mkdir()
    for name in ("01_one.md", "02_two.md"):
        (folder / name).write_text("# Documento\n", encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    given = elsewhere / "kb"
    (given / "imgs").mkdir(parents=True)
    (given / "01_one.md").write_text("# Documento\n", encoding="utf-8")
    (given / "imgs" / "picture.md").write_text("![image](picture.md)\n", encoding="utf-8")

    with pytest.raises(ManifestError, match="02_two.md"):
        load_manifest(written(tmp_path, VALID_YAML))

    assert load_manifest(written(elsewhere, VALID_YAML), kb_dir=given) == manifest(
        ROOT, SET_A, DOC_01
    )
    assert load_manifest(written(elsewhere, VALID_YAML)) == manifest(ROOT, SET_A, DOC_01)

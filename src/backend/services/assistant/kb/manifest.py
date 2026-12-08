"""The tree the knowledge base is described with: one root, the sets under it, the documents.

The file has a version and one list of nodes, and every node has the same eight fields in the
same order: `id`, `kind`, `path`, `title`, `description`, `description_origin`, `metadata` and
`file`. The id is the identifier the node keeps for good, the path says where it hangs: the root
is `root`, a set is `root.<set>` and a document is `root.<set>.<document>`, the segments being
lowercase letters, digits and underscores. A document names the file of the knowledge base it is,
the root and a set name none. The metadata are the ones of the sources document, copied as they
are written there, and nothing here says what keys they have.

The description says what a node is about and `description_origin` says where it comes from:
written by hand, generated, or approved. A node with no description has no origin, and a node
that has an origin a description must have; the two go together and the manifest is read before
the descriptions are written, when both are still empty.

What the file says is checked every time it is read and every problem is reported at once, one per
line: the ids and the paths unique, one root, the paths nested the way they are built, no set
without documents, one file per document and, when the folder of the documents is given, the
files the same on both sides. The checks are the ones `check_manifest` lists; reading the file
adds nothing to them but the shapes it cannot read at all.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import yaml

VERSION = 1
"""The only version of the manifest file this reads and writes."""

NODE_FIELDS = (
    "id",
    "kind",
    "path",
    "title",
    "description",
    "description_origin",
    "metadata",
    "file",
)
"""The fields every node has, in the order the file writes them."""

KINDS = ("root", "set", "document")
"""The kinds of node: the root, the sets under it, the documents under a set."""

ORIGINS = ("manual", "generated", "approved")
"""What the description of a node may come from."""

DescriptionOrigin = Literal["manual", "generated", "approved"]
"""The origin of a description, the three of `ORIGINS`."""

ROOT_PATH = "root"
"""The path of the root node, the first segment of every other path."""

KB_FOLDER = "kb"
"""The folder of the documents, the one that stands next to the file of the manifest."""

SEGMENT = re.compile(r"[a-z0-9_]+")
"""One segment of a path: the part a node adds to the path of the one it hangs under."""

SETS = (  # letter, path segment, title (Italian, shown to the user)
    ("A", "a_installare", "Installare un impianto fotovoltaico con accumulo"),
    ("B", "b_vendere", "Vendere o valorizzare l'energia"),
    ("C", "c_detrazioni", "Detrazioni e IVA"),
    ("D", "d_isee_basso", "Percorsi senza spesa per famiglie con ISEE basso"),
    ("E", "e_cer", "CER e autoconsumo collettivo (quadro nazionale)"),
    ("F", "f_campania", "Regione Campania"),
    ("G", "g_bolletta", "Bolletta, consumi e ISEE (campi dei moduli)"),
)
"""The sets of the knowledge base, in the order the file writes them."""

ROOT_TITLE = "Base di conoscenza BrightSide"
"""The title of the root of the tree, the one the citations show."""

METADATA_KEYS = (
    "area",
    "url",
    "parts_to_index",
    "requirements",
    "status",
    "licence",
    "review",
    "note",
)
"""The keys of a source document its node copies, in the order the file writes them."""


class ManifestError(ValueError):
    """A manifest that does not hold: every problem found in it, one per line."""


@dataclass(frozen=True)
class Node:
    """One node of the tree: the root, a set under it, or a document under a set.

    Args:
        id: The identifier the node keeps for good.
        kind: `root`, `set` or `document`.
        path: Where the node hangs: `root`, `root.<set>` or `root.<set>.<document>`.
        title: The title of the node, the one the citations show.
        description: What the node is about, empty while nobody wrote it.
        description_origin: `manual`, `generated` or `approved`, None while the description is
            empty.
        metadata: The metadata of the node, the ones of the sources document for a document.
        file: The file of the knowledge base the document is, None for the root and for a set.
    """

    id: UUID
    kind: Literal["root", "set", "document"]
    path: str
    title: str
    description: str
    description_origin: DescriptionOrigin | None
    metadata: dict
    file: str | None


@dataclass(frozen=True)
class Manifest:
    """The tree of the knowledge base, in the order the file writes it.

    Args:
        nodes: Every node of the manifest, in the order they are written.
    """

    nodes: tuple[Node, ...]

    def node(self, path: str) -> Node:
        """The node the path names.

        Args:
            path: The path of the node to find.

        Returns:
            Node: The node with that path.

        Raises:
            KeyError: When no node of the manifest has that path.
        """
        for node in self.nodes:
            if node.path == path:
                return node
        raise KeyError(path)

    def children(self, path: str) -> list[Node]:
        """The nodes that hang under `path`, in the order the file writes them.

        Args:
            path: The path of the parent, the root included.

        Returns:
            list[Node]: The children of the node, empty for a document and for a path the
                manifest does not have.
        """
        return [node for node in self.nodes if _parent(node.path) == path]

    def documents(self) -> list[Node]:
        """The documents of the manifest, in the order the file writes them.

        Returns:
            list[Node]: The nodes that are documents.
        """
        return [node for node in self.nodes if node.kind == "document"]


def load_manifest(path: Path, kb_dir: Path | None = None) -> Manifest:
    """Read the manifest and check it against the documents of the knowledge base.

    Args:
        path: The file of the manifest.
        kb_dir: The folder of the documents, `kb` the one next to the file when it is not given.
            The files are checked against it only when the folder is there.

    Returns:
        Manifest: The nodes of the file, in the order they are written.

    Raises:
        ManifestError: When the file does not read, has another version or has a node with a field
            missing or of another type, and for every problem `check_manifest` finds.
    """
    manifest = _read(path)
    folder = path.parent / KB_FOLDER if kb_dir is None else kb_dir
    problems = check_manifest(manifest, _listed(folder))
    if problems:
        raise ManifestError("\n".join(problems))
    return manifest


def _listed(folder: Path) -> list[str] | None:
    """The names of the documents the folder holds, None when the folder is not there.

    Only the Markdown files written in the folder are documents: what stands in the folders under
    it is not, the images being there and not documents.

    Args:
        folder: The folder of the documents, the one next to the file of the manifest.

    Returns:
        list[str] | None: The names of the files, in alphabetical order, or None when there is no
            folder to look into.
    """
    return sorted(path.name for path in folder.glob("*.md")) if folder.is_dir() else None


def check_manifest(manifest: Manifest, kb_files: Iterable[str] | None = None) -> list[str]:
    """Every problem of the manifest, one per line, none when it holds.

    The ids are unique and so are the paths; there is one root and its path is `root`; a set hangs
    under the root and a document hangs under a set, the segments of a path being lowercase
    letters, digits and underscores, and the set a document hangs under has to be there; every set
    has at least one document; a document has a file and nothing else has, and no two documents
    have the same one; when `kb_files` is given the files of the knowledge base are exactly the
    ones the documents name; a description that is not empty says where it comes from and one
    that is empty has no origin; every node has a title.

    Args:
        manifest: The manifest to check.
        kb_files: The names of the documents of the knowledge base, None when there is no folder
            to check them against.

    Returns:
        list[str]: One line for every problem, the rules in the order they are written above.
    """
    problems = _unique_ids(manifest)
    problems += _unique_paths(manifest)
    problems += _one_root(manifest)
    problems += _nested(manifest)
    problems += _sets_without_documents(manifest)
    problems += _files(manifest)
    problems += _kb_files(manifest, kb_files)
    problems += _descriptions(manifest)
    return problems + _titles(manifest)


def dump_manifest(manifest: Manifest, path: Path) -> None:
    r"""Write the manifest file, the nodes in the order they have and the fields in their order.

    What `load_manifest` reads back is the same manifest it wrote, the file being UTF-8 with `\n`
    endings, the keys in the order they are written here and the metadata kept as they are.

    Args:
        manifest: The manifest to write.
        path: The file to write.
    """
    data = {
        "version": VERSION,
        "nodes": [{key: getattr(node, key) for key in NODE_FIELDS} for node in manifest.nodes],
    }
    text = yaml.dump(
        data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, default_flow_style=None
    )
    path.write_text(text, encoding="utf-8", newline="\n")


def build_manifest(
    sources: list[dict],
    kb_files: Iterable[str],
    previous: Manifest | None = None,
) -> Manifest:
    """The tree of the knowledge base, built from the sources file and from its documents.

    The nodes are the root, then every set of `SETS` with the documents that belong to it, the
    documents in the order of their file names. A document is a file of the knowledge base and the
    source that speaks of it: a file with no source is a problem, a source with no file is not a
    document and is left out. The title of a document is the one its source has, written as it is
    there, and so are its metadata, in the order `METADATA_KEYS` writes them, the number being the
    prefix of the file name; a set carries its letter and the root carries nothing.

    The `previous` manifest is the one written before: every node that is still there keeps its id,
    its description and where the description comes from, everything else is written again from the
    sources. A node that is gone is gone, a node that is new has a fresh id and no description.

    Args:
        sources: The documents of the sources file, the list the file has under `documents`.
        kb_files: The names of the Markdown files of the knowledge base.
        previous: The manifest the file had before, None when this is the first one.

    Returns:
        Manifest: The nodes, in the order the file writes them.

    Raises:
        ManifestError: When a file of the knowledge base has no source, and for every problem
            `check_manifest` finds in the tree that was built.
    """
    by_file = {document["file"]: document for document in sources}
    files = sorted(name for name in kb_files if name.endswith(".md"))
    missing = [name for name in files if name not in by_file]
    if missing:
        raise ManifestError(
            "\n".join(f"{name}: no source document has this file" for name in missing)
        )
    kept = {node.path: node for node in previous.nodes} if previous else {}
    nodes = [_built_node(ROOT_PATH, "root", ROOT_TITLE, {}, None, kept)]
    for letter, segment, title in SETS:
        path = f"{ROOT_PATH}.{segment}"
        nodes.append(_built_node(path, "set", title, {"area": letter}, None, kept))
        documents = [name for name in files if by_file[name]["area"] == letter]
        nodes.extend(_document_node(name, by_file[name], path, kept) for name in documents)
    manifest = Manifest(nodes=tuple(nodes))
    problems = check_manifest(manifest, files)
    if problems:
        raise ManifestError("\n".join(problems))
    return manifest


def _built_node(
    path: str,
    kind: Literal["root", "set", "document"],
    title: str,
    metadata: dict,
    file: str | None,
    kept: dict[str, Node],
) -> Node:
    """One node of the tree built now, with what the manifest written before had for its path.

    Args:
        path: Where the node hangs.
        kind: `root`, `set` or `document`.
        title: The title the tree gives it.
        metadata: The metadata of the node.
        file: The file of the knowledge base the document is, None for the root and for a set.
        kept: The nodes of the manifest written before, by path.

    Returns:
        Node: The node, with the id, the description and its origin of the node that was there, or
            a fresh id and nothing written when its path is a new one.
    """
    before = kept.get(path)
    return Node(
        id=before.id if before else uuid4(),
        kind=kind,
        path=path,
        title=title,
        description=before.description if before else "",
        description_origin=before.description_origin if before else None,
        metadata=metadata,
        file=file,
    )


def _document_node(name: str, source: dict, parent: str, kept: dict[str, Node]) -> Node:
    """The node of a document of the knowledge base, under the set its source says.

    Args:
        name: The name of the file of the knowledge base the document is.
        source: The document of the sources file that speaks of it.
        parent: The path of the set the node hangs under.
        kept: The nodes of the manifest written before, by path.

    Returns:
        Node: The node, with the title and the metadata of its source and the prefix of the file
            name for a number.
    """
    prefix = name.split("_", 1)[0].lower()
    metadata = {"number": prefix}
    metadata.update({key: source[key] for key in METADATA_KEYS if key in source})
    return _built_node(f"{parent}.d_{prefix}", "document", source["title"], metadata, name, kept)


class _Dumper(yaml.SafeDumper):
    """The dumper of the file: the items of a list indented under the key they belong to."""

    def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
        """Indent a block sequence, which PyYAML would otherwise leave at its key's indentation.

        Args:
            flow: Whether the node being written is a flow node.
            indentless: Whether PyYAML would keep the sequence at the indentation of its key.
        """
        super().increase_indent(flow, False)


_Dumper.add_representer(UUID, lambda dumper, data: dumper.represent_str(str(data)))


def _read(path: Path) -> Manifest:
    """The nodes of the file, read and turned into nodes, without the rules checked on them.

    Args:
        path: The file of the manifest.

    Returns:
        Manifest: The nodes, in the order they are written.

    Raises:
        ManifestError: When the YAML does not read, when the version is not the one this writes,
            when the file has no list of nodes, and when a node has a field missing or of another
            type. See `_text`, `_mapping` and `_uuid`.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ManifestError(f"{path.name}: the YAML does not read") from error
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        raise ManifestError(f"{path.name}: the file has a version and a list of nodes")
    if data.get("version") != VERSION:
        raise ManifestError(f"{path.name}: version {data.get('version')} is not {VERSION}")
    return Manifest(
        nodes=tuple(_node(entry, index, path.name) for index, entry in enumerate(data["nodes"]))
    )


def _node(entry: dict, index: int, name: str) -> Node:
    """One node of the file, read from the mapping it is written as.

    Args:
        entry: The mapping of the node.
        index: The position of the node in the list, the one the error names.
        name: The name of the file, the one the error names.

    Returns:
        Node: The node, with the fields it is written with.

    Raises:
        ManifestError: When a field is missing or has another type, the id being an identifier,
            `kind` and `description_origin` one of the words they allow.
    """
    where = f"{name} node {index}"
    return Node(
        id=_uuid(entry, "id", where),
        kind=_one_of(entry, "kind", KINDS, where),
        path=_text(entry, "path", where),
        title=_text(entry, "title", where),
        description=_text(entry, "description", where),
        description_origin=_one_of(entry, "description_origin", ORIGINS, where, none=True),
        metadata=_mapping(entry, "metadata", where),
        file=_text(entry, "file", where, none=True),
    )


def _text(entry: dict, key: str, where: str, *, none: bool = False) -> str | None:
    """The text a field of the node is written with.

    Args:
        entry: The mapping of the node.
        key: The field to read.
        where: What the error calls the node.
        none: Whether the field may be written as nothing.

    Returns:
        str | None: The text, None when the field is written as nothing and it may be.

    Raises:
        ManifestError: When the field is missing, when it is not a text, and when it is nothing
            while it may not be.
    """
    if key not in entry:
        raise ManifestError(f"{where}: {key} is missing")
    value = entry[key]
    if value is None and not none:
        raise ManifestError(f"{where}: {key} is not a text")
    if value is not None and not isinstance(value, str):
        raise ManifestError(f"{where}: {key} is not a text")
    return value


def _mapping(entry: dict, key: str, where: str) -> dict:
    """The mapping a field of the node is written as.

    Args:
        entry: The mapping of the node.
        key: The field to read.
        where: What the error calls the node.

    Returns:
        dict: What the field holds.

    Raises:
        ManifestError: When the field is missing or is not a mapping.
    """
    if key not in entry:
        raise ManifestError(f"{where}: {key} is missing")
    value = entry[key]
    if not isinstance(value, dict):
        raise ManifestError(f"{where}: {key} is not a mapping")
    return value


def _uuid(entry: dict, key: str, where: str) -> UUID:
    """The identifier a field of the node is written as.

    Args:
        entry: The mapping of the node.
        key: The field to read.
        where: What the error calls the node.

    Returns:
        UUID: The identifier.

    Raises:
        ManifestError: When the field is missing, is not a text, or is a text that is not an
            identifier.
    """
    value = _text(entry, key, where)
    try:
        return UUID(value)
    except ValueError as error:
        raise ManifestError(f"{where}: {key} is not an identifier") from error


def _one_of(
    entry: dict, key: str, allowed: tuple[str, ...], where: str, *, none: bool = False
) -> str | None:
    """The word a field of the node is written with, one of the words it allows.

    Args:
        entry: The mapping of the node.
        key: The field to read.
        allowed: The words the field may have.
        where: What the error calls the node.
        none: Whether the field may be written as nothing.

    Returns:
        str | None: The word, None when the field is written as nothing and it may be.

    Raises:
        ManifestError: When the field is missing, is not a text, or is a word that is not allowed.
    """
    value = _text(entry, key, where, none=none)
    if value is None:
        return None
    if value not in allowed:
        raise ManifestError(f"{where}: {key} is {value}, expected one of {', '.join(allowed)}")
    return value


def _parent(path: str) -> str:
    """The path the node hangs under, empty for the root.

    Args:
        path: The path of the node.

    Returns:
        str: The path without its last segment, empty when there is no dot to cut it on.
    """
    return path.rsplit(".", 1)[0] if "." in path else ""


def _segment(path: str) -> str:
    """The last segment of a path, the part the node adds to the path of its parent.

    Args:
        path: The path of the node.

    Returns:
        str: The part after the last dot, empty when the path has no dot.
    """
    return path.rsplit(".", 1)[1] if "." in path else ""


def _unique_ids(manifest: Manifest) -> list[str]:
    """One line for every id that more than one node has.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: One line per id written more than once, the paths that share it in their order.
    """
    seen: dict[str, list[str]] = {}
    for node in manifest.nodes:
        seen.setdefault(str(node.id), []).append(node.path)
    return [
        f"duplicate id {node_id}: {', '.join(paths)}"
        for node_id, paths in seen.items()
        if len(paths) > 1
    ]


def _unique_paths(manifest: Manifest) -> list[str]:
    """One line for every path that more than one node has.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: One line per path written more than once.
    """
    seen: dict[str, int] = {}
    for node in manifest.nodes:
        seen[node.path] = seen.get(node.path, 0) + 1
    return [f"duplicate path {path}" for path, times in seen.items() if times > 1]


def _one_root(manifest: Manifest) -> list[str]:
    """One line when the root is not one, and one for every root written with another path.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: What the rule found, nothing when the tree has one root called `root`.
    """
    roots = [node for node in manifest.nodes if node.kind == "root"]
    problems = [] if len(roots) == 1 else [f"{len(roots)} root nodes, one expected"]
    return problems + [
        f"{node.path}: the path of the root is {ROOT_PATH}"
        for node in roots
        if node.path != ROOT_PATH
    ]


def _nested(manifest: Manifest) -> list[str]:
    """One line for every node that does not hang where it should.

    A set hangs under the root and a document hangs under a set, the set being one of the nodes of
    the manifest; the segment a node adds to its parent's path is lowercase letters, digits and
    underscores. The root is not checked here, only the nodes under it.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: One line per node, the first problem it has.
    """
    sets = {node.path for node in manifest.nodes if node.kind == "set"}
    problems: list[str] = []
    for node in manifest.nodes:
        if node.kind == "root":
            continue
        segment = _segment(node.path)
        if not SEGMENT.fullmatch(segment):
            problems.append(f"{node.path}: {segment} is not a path segment")
        elif node.kind == "set" and _parent(node.path) != ROOT_PATH:
            problems.append(f"{node.path}: a set hangs under the root")
        elif node.kind == "document" and _parent(node.path) not in sets:
            problems.append(f"{node.path}: it does not hang under a set")
    return problems


def _sets_without_documents(manifest: Manifest) -> list[str]:
    """One line for every set that has no documents under it.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: One line per set, in the order the file writes them.
    """
    return [
        f"{node.path}: a set has no documents"
        for node in manifest.nodes
        if node.kind == "set"
        and not [c for c in manifest.children(node.path) if c.kind == "document"]
    ]


def _files(manifest: Manifest) -> list[str]:
    """One line for every problem the files of the nodes have.

    A document has a file, nothing else has one, and no two documents have the same one.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: One line per problem, the nodes in the order the file writes them.
    """
    problems: list[str] = []
    seen: dict[str, list[str]] = {}
    for node in manifest.nodes:
        if node.kind == "document":
            if not node.file:
                problems.append(f"{node.path}: a document has no file")
            else:
                seen.setdefault(node.file, []).append(node.path)
        elif node.file:
            problems.append(f"{node.path}: only a document has a file")
    return problems + [
        f"{name}: the file is the file of {' and '.join(paths)}"
        for name, paths in seen.items()
        if len(paths) > 1
    ]


def _kb_files(manifest: Manifest, kb_files: Iterable[str] | None) -> list[str]:
    """One line for every file the knowledge base and the manifest do not agree on.

    The files of the knowledge base are the ones the documents name and the documents are the ones
    the knowledge base has: both sides have to say the same.

    Args:
        manifest: The manifest to check.
        kb_files: The names of the documents of the knowledge base, None when there is nothing to
            check them against.

    Returns:
        list[str]: One line per problem, the files in alphabetical order and the nodes in the
            order the file writes them.
    """
    if kb_files is None:
        return []
    given = set(kb_files)
    listed = {node.file for node in manifest.documents() if node.file}
    problems = [
        f"{name}: a file of the knowledge base is in no document" for name in sorted(given - listed)
    ]
    return problems + [
        f"{node.path}: {node.file} is not a file of the knowledge base"
        for node in manifest.documents()
        if node.file and node.file not in given
    ]


def _descriptions(manifest: Manifest) -> list[str]:
    """One line for every description that does not go with its origin.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: One line per node, in the order the file writes them.
    """
    problems: list[str] = []
    for node in manifest.nodes:
        if node.description and node.description_origin is None:
            problems.append(f"{node.path}: a description with no origin")
        elif not node.description and node.description_origin is not None:
            problems.append(f"{node.path}: an origin with an empty description")
    return problems


def _titles(manifest: Manifest) -> list[str]:
    """One line for every node with no title.

    Args:
        manifest: The manifest to check.

    Returns:
        list[str]: One line per node, in the order the file writes them.
    """
    return [f"{node.path}: the title is empty" for node in manifest.nodes if not node.title]

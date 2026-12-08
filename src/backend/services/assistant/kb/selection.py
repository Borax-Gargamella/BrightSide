"""What the copy of the knowledge base takes with it: the documents and their images.

Only the Markdown documents written in the root of the source folder are documents, and only the
images they reference are copied: the folders of the conversion and of the tools stay behind, and
so do the images that no document references. The copies are byte identical to the files they come
from and keep the path they have in the source folder, and what the destination already holds is
left where it is.

The images of a document are read with the parser of `validation`, which is the only one that says
what an image is, so the two steps see the same ones: the Markdown images and the ones written
inside raw HTML count, the ones inside a fenced code block do not.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from services.assistant.kb.validation import _REMOTE_PREFIXES, _image_references, _parser


@dataclass
class CopyReport:
    """What a copy took with it and what it left behind.

    Args:
        documents: The names of the Markdown documents copied, in alphabetical order.
        images: The paths of the images copied, relative to the source folder, in alphabetical
            order.
        orphan_images: The image files under `imgs/` that no document references, relative to the
            source folder, in alphabetical order.
        missing_images: The referenced paths that were not found under the source folder, as they
            are written in the documents, in alphabetical order.
    """

    documents: list[str]
    images: list[str]
    orphan_images: list[str]
    missing_images: list[str]


def referenced_images(text: str) -> list[str]:
    """The images the document `text` refers to, as paths relative to the source folder.

    The remote images (`http://`, `https://`, `data:`) are left out: they are not files of the
    source folder.

    Args:
        text: The whole text of the document, front matter included.

    Returns:
        list[str]: The paths as they are written, each one once, in the order they first appear.
    """
    found: list[str] = []
    for path, _line in _image_references(_parser().parse(text)):
        if path.startswith(_REMOTE_PREFIXES) or path in found:
            continue
        found.append(path)
    return found


def copy_documents(src: Path, dst: Path) -> CopyReport:
    """Copy the documents of `src` into `dst`, with the images they reference.

    Only the `*.md` files written directly in `src` are documents, and only the images those
    documents reference are copied, each one under the path it has in `src`. A referenced path
    that falls outside `src` is not a file of the source folder and is reported as missing. `dst`
    is created when it is missing.

    Args:
        src: The folder to copy the documents from.
        dst: The folder to copy into.

    Returns:
        CopyReport: What was copied, what no document references and what was not found.
    """
    root = src.resolve()
    destination = dst.resolve()
    destination.mkdir(parents=True, exist_ok=True)

    documents = sorted(path.name for path in root.glob("*.md"))
    referenced: set[str] = set()
    for name in documents:
        referenced.update(referenced_images((root / name).read_text(encoding="utf-8")))
        shutil.copy2(root / name, destination / name)

    copied: list[str] = []
    missing: list[str] = []
    for path in sorted(referenced):
        source = (root / path).resolve()
        if not source.is_relative_to(root) or not source.is_file():
            missing.append(path)
            continue
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied.append(path)

    orphans = sorted(
        path.relative_to(root).as_posix()
        for path in (root / "imgs").rglob("*")
        if path.is_file() and path.relative_to(root).as_posix() not in referenced
    )

    return CopyReport(
        documents=documents,
        images=copied,
        orphan_images=orphans,
        missing_images=missing,
    )

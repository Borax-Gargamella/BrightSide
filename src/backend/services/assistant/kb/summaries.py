"""The summaries the agents write for the chunks of the build, one file per document.

The build does not write the summaries, the agents do, one file per document of the knowledge base
under `src/knowledge_base/summaries/`, named after the number of the document it describes. The
file names the document node it belongs to and lists its summaries, and every summary is tied to
the chunk it describes by the hash of the text that is indexed: a chunk that changes loses the
summary written for it, and a summary whose chunk is gone is reported and left unused.

A summary is a search key, and the short description of a source the citizen is shown under an
answer: it never reaches the model that answers. The build reads the files, attaches each summary
to the chunk its hash points at and asks the model for the embedding of that summary, the batches
going one at a time.

What the files say is checked as they are read and every problem is reported at once, one per line:
a file that does not read, a file without its document or without its list of summaries, an entry
with a key missing or of another shape, a hash that is not 64 hexadecimal characters, a summary
that is empty or written on more than one line, a hash that two entries have in common.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

from external.llm_client_interface import LlmClientInterface
from models.knowledge_base_content import KnowledgeBaseContent

STRUCTURED = "structured"
"""The index profile of the chunks that have a summary; the `b0` ones have none."""

BATCH_SIZE = 128
"""How many summaries go to the model at a time."""

HASH_LENGTH = 64
"""The length of the hash of a chunk, the sha256 of the text the build indexes."""

HASH = re.compile(r"[0-9a-fA-F]{64}")
"""The hash of a chunk, as the file writes it: 64 hexadecimal characters."""

ENTRY_FIELDS = ("content_hash", "heading_path", "summary")
"""The fields every summary of a file has, in the order the file writes them."""

DOCUMENT_KEY = "document"
"""The key of the file with the path of the document the summaries belong to."""

SUMMARIES_KEY = "summaries"
"""The key of the file with the list of the summaries it writes."""


class SummaryError(Exception):
    """The written summaries do not match the chunks of the build.

    The message lists every problem found, one per line.
    """


@dataclass(frozen=True)
class WrittenSummary:
    """One summary an agent wrote for one chunk of the build.

    Args:
        document: The path of the document node the summary belongs to.
        content_hash: The hash of the text of the chunk the summary describes.
        heading_path: The headings the chunk sits under, from the title of the document down.
        summary: What the chunk is about, one line of Italian text.
    """

    document: str
    content_hash: str
    heading_path: list[str]
    summary: str


def load_summaries(directory: Path) -> dict[str, WrittenSummary]:
    """The summaries the agents wrote, by the hash of the chunk each one describes.

    Every `*.yaml` file of the folder is read, the files in the order of their names and their
    entries in the order they are written; a folder that is not there has nothing written in it.

    Args:
        directory: The folder the summaries are written in.

    Returns:
        dict[str, WrittenSummary]: Every summary of every file, by content hash.

    Raises:
        SummaryError: When a file does not read or does not have the shape it should, when an
            entry has a key missing or a field of another shape, and when two entries have the
            same hash, in the same file or in another one.
    """
    if not directory.is_dir():
        return {}
    problems: list[str] = []
    found: dict[str, WrittenSummary] = {}
    for path in sorted(directory.glob("*.yaml"), key=lambda item: item.name):
        for summary in _read(path, problems):
            if summary.content_hash in found:
                problems.append(f"{path.name}: {summary.content_hash} is written twice")
                continue
            found[summary.content_hash] = summary
    if problems:
        raise SummaryError("\n".join(problems))
    return found


def dump_summaries(path: Path, document: str, summaries: list[WrittenSummary]) -> None:
    """Write the summaries of one document, the way `load_summaries` reads them back.

    Args:
        path: The file to write, the one named after the number of the document.
        document: The path of the document node the summaries belong to.
        summaries: The summaries to write, in the order they are written.
    """
    data = {
        DOCUMENT_KEY: document,
        SUMMARIES_KEY: [{key: getattr(item, key) for key in ENTRY_FIELDS} for item in summaries],
    }
    text = yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False)
    path.write_text(text, encoding="utf-8", newline="\n")


def attach_summaries(
    contents: list[KnowledgeBaseContent],
    summaries: Mapping[str, WrittenSummary],
    llm: LlmClientInterface,
    *,
    batch_size: int = BATCH_SIZE,
) -> list[str]:
    """Attach every written summary to the chunk it describes and ask for its embedding.

    Only the chunks of the `structured` profile have a summary, the `b0` ones being left with
    neither summary nor embedding, a summary written for one of them being left where it is. Every
    structured chunk must have a summary written for its hash: when even one of them is missing
    nothing is touched and nothing is asked to the model, the error listing every chunk that is
    missing one. The summaries that are there go to the model `batch_size` at a time, with the
    title of the document each chunk belongs to.

    Args:
        contents: The chunks of the build, the ones the summaries were written for.
        summaries: The written summaries, by content hash, as `load_summaries` gives them back.
        llm: The connector the embeddings are asked for.
        batch_size: How many summaries go to the model at a time.

    Returns:
        list[str]: The hashes of the summaries that belong to no chunk of `contents`, in order:
            the summaries of a chunk that changed or went away, which the build reports and does
            not use.

    Raises:
        SummaryError: When a structured chunk has no summary with its hash, every one of them
            listed on its own line, before anything is asked to the model.
    """
    structured = [content for content in contents if content.index_profile == STRUCTURED]
    missing = [content for content in structured if content.content_hash not in summaries]
    if missing:
        raise SummaryError("\n".join(_missing_line(content) for content in missing))
    for start in range(0, len(structured), batch_size):
        batch = structured[start : start + batch_size]
        vectors = llm.embed(
            [summaries[content.content_hash].summary for content in batch],
            role="document",
            titles=[content.title for content in batch],
        )
        for content, vector in zip(batch, vectors, strict=True):
            content.summary = summaries[content.content_hash].summary
            content.summary_embedding = vector
    used = {content.content_hash for content in contents}
    return sorted(content_hash for content_hash in summaries if content_hash not in used)


def _read(path: Path, problems: list[str]) -> list[WrittenSummary]:
    """The summaries one file holds, the problems it has going into `problems`.

    Args:
        path: The file to read.
        problems: The problems found so far, one per line, the ones of this file being added.

    Returns:
        list[WrittenSummary]: The entries that are sound, in the order the file writes them,
            nothing when the file does not read or does not have the shape it should.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        problems.append(f"{path.name}: the YAML does not read")
        return []
    if not _is_file(data):
        problems.append(f"{path.name}: the file has a document and a list of summaries")
        return []
    summaries = []
    for index, entry in enumerate(data[SUMMARIES_KEY]):
        problem = _problem(entry, f"{path.name} entry {index}")
        if problem is not None:
            problems.append(problem)
            continue
        summaries.append(_summary(data[DOCUMENT_KEY], entry))
    return summaries


def _is_file(data: object) -> bool:
    """Whether what the file read as is a document and a list of summaries.

    Args:
        data: What the YAML of the file read as.

    Returns:
        bool: True when the file has a text for its document and a list for its summaries.
    """
    return (
        isinstance(data, dict)
        and isinstance(data.get(DOCUMENT_KEY), str)
        and isinstance(data.get(SUMMARIES_KEY), list)
    )


def _problem(entry: object, where: str) -> str | None:
    """The first problem an entry of a file has, None when it has none.

    Args:
        entry: What the entry read as.
        where: What the error calls the entry, the file it is written in and its position.

    Returns:
        str | None: One line for the first problem the entry has, None when every field of
            `CHECKS` is there and is what it should be.
    """
    if not isinstance(entry, dict):
        return f"{where}: the entry is not a mapping"
    for key, check, problem in CHECKS:
        if key not in entry:
            return f"{where}: {key} is missing"
        if not check(entry[key]):
            return f"{where}: {key} {problem}"
    return None


def _summary(document: str, entry: dict) -> WrittenSummary:
    """One entry of a file, the one `_problem` found nothing wrong with.

    Args:
        document: The path of the document the file belongs to.
        entry: The entry, with every field it needs.

    Returns:
        WrittenSummary: The summary, with the document of the file it is written in.
    """
    return WrittenSummary(
        document=document,
        content_hash=entry["content_hash"],
        heading_path=entry["heading_path"],
        summary=entry["summary"],
    )


def _missing_line(content: KnowledgeBaseContent) -> str:
    """The line that says a chunk of the build has no summary written for it.

    Args:
        content: The chunk with no summary.

    Returns:
        str: The title of its document, its topic and the hash of its text, on one line.
    """
    return f"{content.title} / {content.topic}: no summary written for {content.content_hash}"


def _is_hash(value: object) -> bool:
    """Whether the value is the hash of a chunk: 64 hexadecimal characters.

    Args:
        value: What the field of the entry read as.

    Returns:
        bool: True when the value is a text of 64 hexadecimal characters.
    """
    return isinstance(value, str) and HASH.fullmatch(value) is not None


def _is_heading_path(value: object) -> bool:
    """Whether the value is a heading path: a list of texts, the title of the document first.

    Args:
        value: What the field of the entry read as.

    Returns:
        bool: True when the value is a list and everything in it is a text.
    """
    return isinstance(value, list) and all(isinstance(part, str) for part in value)


def _is_summary(value: object) -> bool:
    """Whether the value is a summary: one line of text, and not an empty one.

    Args:
        value: What the field of the entry read as.

    Returns:
        bool: True when the value is a text with something in it and no line breaks.
    """
    return isinstance(value, str) and bool(value.strip()) and "\n" not in value


CHECKS = (
    ("content_hash", _is_hash, f"is not {HASH_LENGTH} hexadecimal characters"),
    ("heading_path", _is_heading_path, "is not a list of texts"),
    ("summary", _is_summary, "is not one line of text"),
)
"""The fields every entry has, what each of them must be, and how the error says it."""


class _Dumper(yaml.SafeDumper):
    """The dumper of the file: the items of a list indented under the key they belong to."""

    def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
        """Indent a block sequence, which PyYAML would otherwise leave at its key's indentation.

        Args:
            flow: Whether the node being written is a flow node.
            indentless: Whether PyYAML would keep the sequence at the indentation of its key.
        """
        super().increase_indent(flow, False)

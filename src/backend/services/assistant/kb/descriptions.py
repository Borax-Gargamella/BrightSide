"""The descriptions the manifest has not been given yet, written by the language model.

Every node that has no description and no origin gets one: a document is described from what its
file holds, a set and the root from the descriptions their children have just been given, which
is why the documents are asked first, then the sets, then the root. A description that is already
there is left alone, whoever wrote it, and so is a node the caller did not ask for.

The answer of the model is taken as it comes, only stripped of the spaces at its edges: an answer
that comes back empty or longer than `MAX_DESCRIPTION_CHARS` is refused, the node keeps no
description and the reason goes back to the caller, which goes on with the others. The prompts are
in Italian, the language the descriptions are written in.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

from errors import ExternalServiceError
from external.llm_client_interface import LlmClientInterface
from services.assistant.kb.manifest import Manifest, Node, _parent
from services.assistant.kb.validation import _body, _headings, _parser

MAX_DESCRIPTION_CHARS = 480
"""The longest description the model may write, the one the schema of the answer repeats."""

MIN_DESCRIPTION_CHARS = 60
"""The shortest description the schema lets the model write."""

SAMPLE_CHARS = 1500
"""The most characters of the body of a document the model is given to read."""

MAX_HEADINGS = 40
"""The most headings of a document the model is given, in the order they are written."""

MAX_TOKENS = 256
"""The largest answer asked for: a description is one sentence long."""

DESCRIPTION_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {
            "type": "string",
            "minLength": MIN_DESCRIPTION_CHARS,
            "maxLength": MAX_DESCRIPTION_CHARS,
            "pattern": '^[^`"\n]*$',
        }
    },
    "required": ["description"],
    "additionalProperties": False,
}
"""The shape of the answer: one object with the description and nothing else.

The pattern keeps quotes, backticks and line breaks out of the description: a small model left
free to write them closes its sentence with stray marks.
"""

SYSTEM = (
    "Descrivi in italiano un documento di una base di conoscenza su fotovoltaico, energia, bonus "
    "e comunità energetiche. La descrizione serve a capire se il documento risponde a una "
    "domanda. Scrivi UNA sola frase, tra 120 e 250 caratteri, che dice di che cosa tratta e per "
    "quali domande serve. Usa solo parole e fatti del materiale: nessuna data, importo, numero o "
    "ente che non sia scritto nel materiale. Comincia direttamente dall'argomento (per esempio "
    "«Regole per…», «Requisiti e passaggi per…», «Elenco dei…»), mai con «Questo documento», "
    "«Questa delibera» o «La base di conoscenza». Niente virgolette, niente apici, niente a capo."
)
"""The system message of a document: what the description is and what it may say."""

SET_SYSTEM = (
    "Descrivi in italiano un gruppo di documenti di una base di conoscenza su fotovoltaico, "
    "energia, bonus e comunità energetiche, partendo dall'elenco dei documenti che contiene. "
    "Scrivi UNA sola frase, tra 120 e 250 caratteri, che riassume i temi comuni del gruppo, "
    "senza copiare la descrizione di un singolo documento e senza nominare temi che l'elenco non "
    "contiene. Comincia direttamente dall'argomento, mai con «Questo gruppo», «Il gruppo "
    "documentale» o «La base di conoscenza». Niente virgolette, niente apici, niente a capo."
)
"""The system message of a set and of the root, described from the list of their children."""

TITLE_LABEL = "Titolo:"
"""What the message puts before the title of the node to describe."""

PARTS_LABEL = "Parti presenti nella base:"
"""What the message puts before the parts of a document that are in the knowledge base."""

HEADINGS_LABEL = "Titoli del documento:"
"""What the sample of a document puts before the headings it lists."""

BODY_LABEL = "Inizio del testo:"
"""What the sample of a document puts before the beginning of its body."""

CHILD_PREFIX = "- "
"""What every line of the list of children of a set or of the root starts with."""

INDENT = "  "
"""The two spaces every level beyond the first indents its heading by."""

ORDER = ("document", "set", "root")
"""The order the nodes are described in: the sets and the root see their children already done."""


def document_sample(markdown: str) -> str:
    """What a document is described from: its headings and the beginning of its body.

    The front matter is not part of the sample. The headings are the ones the parser of the
    documents sees, in the order they are written, at most `MAX_HEADINGS` of them, one per line
    and indented by `INDENT` for every level beyond the first; an empty line separates them from
    the first `SAMPLE_CHARS` characters of the body.

    Args:
        markdown: The whole text of the document, front matter included.

    Returns:
        str: The two lists the model reads, under their labels.
    """
    tokens = _parser().parse(markdown)
    headings = list(_headings(tokens))[:MAX_HEADINGS]
    lines = [HEADINGS_LABEL, *(f"{INDENT * (level - 1)}{text}" for _, level, text in headings)]
    return "\n".join([*lines, "", BODY_LABEL, _body(markdown, tokens)[:SAMPLE_CHARS]])


def describe_node(node: Node, sample: str, llm: LlmClientInterface) -> str:
    """The description the model writes for one node, from the sample it is given.

    Args:
        node: The node to describe, a document, a set or the root.
        sample: What the model reads to describe it: `document_sample` for a document, the list of
            the children it has for a set and for the root.
        llm: The connector to ask.

    Returns:
        str: The description, without the spaces at its edges.

    Raises:
        ValueError: The answer came back empty, or longer than `MAX_DESCRIPTION_CHARS`.
        ExternalServiceError: The connector fails, the caller of this decides what to do.
    """
    answer = llm.complete_json(
        SYSTEM if node.kind == "document" else SET_SYSTEM,
        _user_message(node, sample),
        schema=DESCRIPTION_SCHEMA,
        max_tokens=MAX_TOKENS,
    )
    description = str(answer.get("description", "")).strip()
    if not description:
        raise ValueError("the model answered with nothing")
    if len(description) > MAX_DESCRIPTION_CHARS:
        raise ValueError(
            f"the model wrote {len(description)} characters, "
            f"the most allowed are {MAX_DESCRIPTION_CHARS}"
        )
    return description


def describe_manifest(
    manifest: Manifest,
    kb_dir: Path,
    llm: LlmClientInterface,
    *,
    only: Iterable[str] | None = None,
) -> tuple[Manifest, list[str]]:
    """The same manifest with the descriptions the nodes that have none are given.

    Only the nodes with an empty description and no origin are asked for, and when `only` is given
    only those of its paths that are still empty. The documents go first, then the sets, then the
    root, so that a set and the root are described from the children that have just been described.
    Every description written is marked as generated; a node the model refuses to describe, or
    whose answer is refused, is left as it was and goes into the problems.

    Args:
        manifest: The manifest to describe.
        kb_dir: The folder the documents are read from.
        llm: The connector to ask.
        only: The paths to describe, when not every node with no description is wanted.

    Returns:
        tuple: The manifest, with the same nodes in the same order, and one line per node that was
            left without a description, the path and the reason.
    """
    nodes = list(manifest.nodes)
    positions = {node.path: index for index, node in enumerate(nodes)}
    problems: list[str] = []
    for node in _to_describe(nodes, only):
        try:
            description = describe_node(node, _sample(nodes, node, kb_dir), llm)
        except (ValueError, ExternalServiceError) as error:
            problems.append(f"{node.path}: {error}")
            continue
        nodes[positions[node.path]] = replace(
            node, description=description, description_origin="generated"
        )
    return Manifest(nodes=tuple(nodes)), problems


def _to_describe(nodes: list[Node], only: Iterable[str] | None) -> list[Node]:
    """The nodes to ask for, in the order they are described.

    Args:
        nodes: The nodes of the manifest, in the order the file writes them.
        only: The paths to describe, None for every node that has no description and no origin.

    Returns:
        list[Node]: The nodes to describe, the documents first, then the sets, then the root, each
            group in the order the manifest writes it.
    """
    wanted = set(only) if only is not None else None
    todo = [
        node
        for node in nodes
        if not node.description
        and node.description_origin is None
        and (wanted is None or node.path in wanted)
    ]
    return sorted(todo, key=lambda node: ORDER.index(node.kind))


def _sample(nodes: list[Node], node: Node, kb_dir: Path) -> str:
    """What the model is given to describe one node with.

    Args:
        nodes: The nodes of the manifest as they stand now, the descriptions written so far too.
        node: The node to describe.
        kb_dir: The folder the documents are read from.

    Returns:
        str: The sample of the document, the list of the children for a set and for the root.
    """
    if node.kind != "document":
        return _children_sample(nodes, node.path)
    return document_sample((kb_dir / str(node.file)).read_text(encoding="utf-8"))


def _children_sample(nodes: list[Node], path: str) -> str:
    """The children of a node, one per line, the description they have left out when they have none.

    Args:
        nodes: The nodes of the manifest as they stand now, the descriptions written so far too.
        path: The path of the node the children hang under.

    Returns:
        str: One line per child, in the order the manifest writes them.
    """
    return "\n".join(
        f"{CHILD_PREFIX}{child.title}: {child.description}"
        if child.description
        else f"{CHILD_PREFIX}{child.title}"
        for child in nodes
        if _parent(child.path) == path
    )


def _user_message(node: Node, sample: str) -> str:
    """The message the model is sent for one node: its title, its parts, the sample.

    Args:
        node: The node to describe.
        sample: What it is described from.

    Returns:
        str: The title on its line, the parts of the document on theirs when it has them, the
            sample last.
    """
    lines = [f"{TITLE_LABEL} {node.title}"]
    parts = node.metadata.get("parts_to_index")
    if parts:
        lines.append(f"{PARTS_LABEL} {parts}")
    return "\n".join([*lines, sample])

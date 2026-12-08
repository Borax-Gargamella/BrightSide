"""A small knowledge base index with known vectors, for the search tests on PostgreSQL.

The tree is a root, two sets and three documents:

    root
    ├── root.a_set            (set "A")
    │   ├── root.a_set.d_alpha    chunks alpha_0, alpha_1 · window alpha_w
    │   └── root.a_set.d_beta     chunks beta_0, beta_1   · window beta_w
    └── root.b_set            (set "B")
        └── root.b_set.d_gamma    chunks gamma_0, gamma_1 · window gamma_w

Every vector is a mix of axes of the 768-dimensional space, so the cosine order of any search is
known in advance:

- the text vector of chunk or window `name` is the axis `AXIS[name]`;
- the summary vector of chunk `name` is the axis `SUMMARY_AXIS[name]`;
- the description vector of node `path` is the axis `DESCRIPTION_AXIS[path]`.

`query(...)` builds a query vector with decreasing weights on the axes of the names it is given, so
`query("beta_1", "alpha_0")` puts beta_1 first and alpha_0 second, and gives every other row the
same similarity, zero. The texts carry Italian words, so the lexical search can be tested too: the
words of each chunk are in `WORDS`.
"""

import math
import uuid
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from dao.assistant_dao import AssistantDAO
from models import IndexBuild, KbNode, KbSection, KnowledgeBaseContent

DIMENSIONS = 768
"""The dimension of every vector of the index."""

CHUNKS = ("alpha_0", "alpha_1", "beta_0", "beta_1", "gamma_0", "gamma_1")
"""The chunks of the `structured` profile, two per document, in the order they are written."""

WINDOWS = ("alpha_w", "beta_w", "gamma_w")
"""The windows of the `b0` profile, one per document."""

AXIS = {name: index for index, name in enumerate(CHUNKS + WINDOWS)}
"""The axis of the text vector of each chunk and window."""

SUMMARY_AXIS = {name: 100 + index for index, name in enumerate(CHUNKS)}
"""The axis of the summary vector of each chunk."""

DOCUMENTS = {
    "root.a_set.d_alpha": "alpha",
    "root.a_set.d_beta": "beta",
    "root.b_set.d_gamma": "gamma",
}
"""The documents, by path, with the short name their chunks start with."""

SETS = ("root.a_set", "root.b_set")
"""The two sets under the root."""

DESCRIPTION_AXIS = {path: 200 + index for index, path in enumerate((*SETS, *DOCUMENTS))}
"""The axis of the description vector of each set and document (the root has none)."""

WORDS = {
    "alpha_0": "Le detrazioni fiscali per i pannelli fotovoltaici sul tetto della casa.",
    "alpha_1": "La detrazione spetta anche per le batterie di accumulo installate insieme.",
    "beta_0": "Il distributore deve inviare il preventivo di connessione entro venti giorni.",
    "beta_1": "Il preventivo indica il corrispettivo per la connessione alla rete elettrica.",
    "gamma_0": "Una comunità energetica rinnovabile condivide l'energia tra i suoi soci.",
    "gamma_1": "Possono essere soci della comunità le famiglie, i comuni e le piccole imprese.",
    "alpha_w": "detrazioni fiscali pannelli fotovoltaici batterie di accumulo",
    "beta_w": "preventivo di connessione distributore corrispettivo rete",
    "gamma_w": "comunità energetica rinnovabile soci famiglie comuni imprese",
}
"""The text of every chunk and window: what `embed_text` and `lex` are made of."""

HEADINGS = {
    "alpha": ["Detrazioni", "Fotovoltaico"],
    "beta": ["Connessione", "Preventivo"],
    "gamma": ["Comunità energetiche", "Soci"],
}
"""The heading path of the section the chunks of each document are in."""


def axis_vector(*weights: tuple[int, float]) -> list[float]:
    """A vector with the given weights on the given axes, zero elsewhere, of unit length.

    Args:
        weights: Pairs of (axis, weight).

    Returns:
        list[float]: The normalised vector.
    """
    vector = [0.0] * DIMENSIONS
    for axis, weight in weights:
        vector[axis] += weight
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def query(*names: str, axes: dict[str, int] | None = None) -> list[float]:
    """A query vector that ranks the given rows first, in the given order.

    Args:
        names: Names of chunks or windows (or paths, with `axes=DESCRIPTION_AXIS`), best first.
        axes: Which table of axes the names are looked up in, `AXIS` when None.

    Returns:
        list[float]: Weights 1, 1/2, 1/4… on the axes of the names.
    """
    table = AXIS if axes is None else axes
    return axis_vector(*((table[name], 0.5**index) for index, name in enumerate(names)))


@dataclass
class SmallIndex:
    """The ids of what `write_small_index` wrote.

    Args:
        nodes: The id of every node, by path.
        contents: The id of every chunk and window, by name.
        sections: The id of the section of every document, by short name.
    """

    nodes: dict[str, uuid.UUID] = field(default_factory=dict)
    contents: dict[str, int] = field(default_factory=dict)
    sections: dict[str, int] = field(default_factory=dict)

    def name_of(self, content_id: int) -> str:
        """The name of the chunk or window with the given id."""
        return next(name for name, value in self.contents.items() if value == content_id)


def _node(path: str, kind: str, parent: KbNode | None) -> KbNode:
    axis = DESCRIPTION_AXIS.get(path)
    return KbNode(
        id=uuid.uuid4(),
        kind=kind,
        path=path,
        parent=parent,
        title=f"Titolo di {path.rsplit('.', 1)[-1]}",
        description=f"Descrizione di {path}.",
        description_origin="approved",
        description_embedding=axis_vector((axis, 1.0)) if axis is not None else None,
        node_metadata={},
        file=f"{DOCUMENTS[path]}.md" if path in DOCUMENTS else None,
    )


def write_small_index(session: Session) -> SmallIndex:
    """Write the small index through `AssistantDAO.replace_index` and give back its ids.

    Args:
        session: The session of the test database (PostgreSQL, with every table created).

    Returns:
        SmallIndex: The ids of the nodes, sections, chunks and windows.
    """
    root = _node("root", "root", None)
    sets = {path: _node(path, "set", root) for path in SETS}
    documents = {path: _node(path, "document", sets[path.rsplit(".", 1)[0]]) for path in DOCUMENTS}
    sections, contents = {}, {}
    for path, short in DOCUMENTS.items():
        document = documents[path]
        section = KbSection(
            document=document,
            parent=None,
            level=2,
            heading=HEADINGS[short][-1],
            heading_path=HEADINGS[short],
            position=0,
            span_start=0,
            span_end=200,
            token_count=40,
        )
        sections[short] = section
        names = [name for name in CHUNKS if name.startswith(short)] + [f"{short}_w"]
        for position, name in enumerate(names):
            structured = not name.endswith("_w")
            text = WORDS[name]
            contents[name] = KnowledgeBaseContent(
                document=document,
                section=section if structured else None,
                index_profile="structured" if structured else "b0",
                position=position,
                title=document.title,
                topic=" › ".join(HEADINGS[short]) if structured else "",
                text=text,
                embed_text=text,
                embedding=axis_vector((AXIS[name], 1.0)),
                summary=f"Riassunto di {name}." if structured else None,
                summary_embedding=axis_vector((SUMMARY_AXIS[name], 1.0)) if structured else None,
                token_count=len(text.split()),
                span_start=position * 100,
                span_end=position * 100 + len(text),
                content_hash=f"{AXIS[name]:064x}",
            )
    build = IndexBuild(embedding_model="test-embedding", embedding_dim=DIMENSIONS, counts={})
    AssistantDAO(session).replace_index(
        [root, *sets.values(), *documents.values()],
        list(sections.values()),
        list(contents.values()),
        build,
    )
    return SmallIndex(
        nodes={node.path: node.id for node in (root, *sets.values(), *documents.values())},
        contents={name: content.id for name, content in contents.items()},
        sections={short: section.id for short, section in sections.items()},
    )

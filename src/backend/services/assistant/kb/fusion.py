r"""Fuse the channels of a retrieval into the candidates the reranker is given.

The primary channel is the dense one on the text, the baseline B0, and it is a guarantee: every one
of its candidates reaches the reranker, in its own order and exactly as it is. The other channels,
the lexical one, the summaries, the scoped, the context and the previous turn, can only add to
them: their candidates are merged with a Reciprocal Rank Fusion, each one scoring the sum of
`1 / (k + rank)` over the channels that list it, and at most `extra` of them are appended, the best
scoring first and, at an equal score, the one with the smaller `content_id`.

An id the primary channel already holds is never added again, and an id a channel lists twice is
counted once, at its first position there. Each added candidate carries the channel it ranks best
in, the first of them in the order `others` lists when two tie, and the document of that occurrence.
With nothing to add, the result is the primary channel with its duplicates taken off.
"""

from __future__ import annotations

import uuid

from dao.assistant_dao_interface import Hit

RRF_K = 60
"""How much the rank of a channel is dampened by, the `k` of the Reciprocal Rank Fusion."""

EXTRA = 64
"""The most candidates the channels other than the primary one may add."""


def fuse(
    primary: list[Hit], others: dict[str, list[Hit]], k: int = RRF_K, extra: int = EXTRA
) -> list[Hit]:
    """The candidates of every channel, the primary ones first and at most `extra` added ones.

    Args:
        primary: The candidates of the primary channel, in the order it ranks them. They all stay
            and stay as they are; a `content_id` it lists twice keeps its first hit.
        others: The candidates of the other channels, by channel name, each channel in the order
            it ranks them. Only the ids the primary channel does not hold can be added.
        k: The dampening of the Reciprocal Rank Fusion.
        extra: The most candidates the other channels may add.

    Returns:
        list[Hit]: `primary` without its duplicates, then the best `extra` candidates of the other
            channels by descending score, the ties broken by the smaller `content_id`, each one
            carrying the channel it ranks best in and the document of that occurrence.
    """
    kept: list[Hit] = []
    seen: set[int] = set()
    for hit in primary:
        if hit.content_id in seen:
            continue
        seen.add(hit.content_id)
        kept.append(hit)

    scores: dict[int, float] = {}
    best: dict[int, tuple[int, str, uuid.UUID]] = {}
    for channel, hits in others.items():
        for content_id, (rank, document_id) in _first_positions(hits).items():
            if content_id in seen:
                continue
            scores[content_id] = scores.get(content_id, 0.0) + 1 / (k + rank)
            if content_id not in best or rank < best[content_id][0]:
                best[content_id] = (rank, channel, document_id)

    ranked = sorted(best, key=lambda content_id: (-scores[content_id], content_id))
    added = []
    for content_id in ranked[:extra]:
        _, channel, document_id = best[content_id]
        added.append(Hit(content_id, document_id, scores[content_id], channel))
    return [*kept, *added]


def _first_positions(hits: list[Hit]) -> dict[int, tuple[int, uuid.UUID]]:
    """Where each candidate of one channel stands first, in the order the channel lists them.

    Args:
        hits: The candidates of the channel, best first.

    Returns:
        dict[int, tuple[int, uuid.UUID]]: For every content, its 1-based rank and the document of
            the first hit of the channel that carries it, in the order the contents first appear.
    """
    positions: dict[int, tuple[int, uuid.UUID]] = {}
    for rank, hit in enumerate(hits, start=1):
        positions.setdefault(hit.content_id, (rank, hit.document_id))
    return positions

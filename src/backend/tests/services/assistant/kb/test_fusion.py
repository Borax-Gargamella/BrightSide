"""Fuse the channels of a retrieval into the candidates the reranker is given.

The primary channel is the baseline B0 and it is a guarantee: all its candidates stay, in their own
order and unchanged. The other channels only add, ranked by Reciprocal Rank Fusion and capped at
`EXTRA`. The tests build their own hits, one document per `content_id` and one hit per channel, and
check which candidates are kept, in which order, with which score and with which channel.
"""

import uuid

import pytest

from dao.assistant_dao_interface import Hit
from services.assistant.kb.fusion import EXTRA, RRF_K, fuse

DOCUMENTS: dict[int, uuid.UUID] = {}
"""The document each `content_id` of the tests belongs to, the same one wherever it is found."""


def document(content_id: int) -> uuid.UUID:
    """The document of `content_id`, made once and kept for the whole run.

    Args:
        content_id: The content the document belongs to.

    Returns:
        uuid.UUID: Its document, the same one on every call.
    """
    return DOCUMENTS.setdefault(content_id, uuid.uuid4())


def hit(content_id: int, channel: str, score: float = 1.0) -> Hit:
    """One candidate of `channel`, on the document of `content_id`.

    Args:
        content_id: The content the channel found.
        channel: The name of the channel that found it.
        score: The score the channel gives it, none of the fusion's business.

    Returns:
        Hit: The candidate, as the channel hands it over.
    """
    return Hit(content_id, document(content_id), score, channel)


def hits(channel: str, *content_ids: int) -> list[Hit]:
    """The candidates of one channel, in the order the channel ranks them.

    Args:
        channel: The name of the channel.
        *content_ids: Its candidates, best first.

    Returns:
        list[Hit]: One hit per content, in the order given.
    """
    return [hit(content_id, channel) for content_id in content_ids]


def score(*ranks: int) -> float:
    """The score Reciprocal Rank Fusion gives to a candidate, summing its channels in order.

    Args:
        *ranks: The rank it holds in each channel that lists it, in the order of the channels.

    Returns:
        float: The sum of `1 / (RRF_K + rank)` over the ranks given.
    """
    return sum(1 / (RRF_K + rank) for rank in ranks)


def test_fuse_keeps_all_primary_hits():
    primary = [hit(n, "dense") for n in range(128)]
    others = {
        "lexical": hits("lexical", *range(200, 260)),
        "summary": hits("summary", *range(300, 360)),
    }

    result = fuse(primary, others)

    assert result[: len(primary)] == primary
    added = result[len(primary) :]
    assert len(added) == EXTRA
    # The two channels tie at every rank, and the tie goes to the smaller `content_id`: the two
    # candidates of each rank come out in the order of their ids, the lexical one first.
    assert [(item.content_id, item.channel) for item in added] == [
        pair for rank in range(32) for pair in ((200 + rank, "lexical"), (300 + rank, "summary"))
    ]
    assert all(
        item.score == pytest.approx(score(index // 2 + 1)) for index, item in enumerate(added)
    )
    assert all(item.document_id == document(item.content_id) for item in added)


def test_fuse_ties_break_on_the_smaller_content_id():
    """The two channels tie at every rank and the order of the dictionary does not matter."""
    primary = [hit(n, "dense") for n in range(128)]
    others = {
        "summary": hits("summary", *range(300, 360)),
        "lexical": hits("lexical", *range(200, 260)),
    }

    result = fuse(primary, others)

    added = result[len(primary) :]
    assert len(added) == EXTRA
    assert [item.content_id for item in added] == [
        content_id for rank in range(32) for content_id in (200 + rank, 300 + rank)
    ]
    assert [item.channel for item in added] == ["lexical", "summary"] * 32


def test_fuse_adds_at_most_extra():
    primary = [hit(n, "dense") for n in range(10)]
    others = {
        "lexical": hits("lexical", *range(100, 200)),
        "summary": hits("summary", *range(200, 300)),
    }

    assert len(fuse(primary, others)) == len(primary) + EXTRA
    assert len(fuse(primary, others, extra=5)) == len(primary) + 5


def test_fuse_removes_duplicates():
    """A content listed twice keeps its first place, in the primary channel and in a channel too."""
    first, shared, second = hit(1, "dense"), hit(7, "dense"), hit(2, "dense")
    primary = [first, shared, second, hit(1, "dense")]
    others = {
        "lexical": [hit(7, "lexical"), hit(9, "lexical"), hit(10, "lexical")],
        "summary": [hit(9, "summary"), hit(11, "summary"), hit(11, "summary")],
    }

    result = fuse(primary, others)

    assert [item.content_id for item in result] == [1, 7, 2, 9, 11, 10]
    assert result[:3] == [first, shared, second]
    assert [item for item in result if item.content_id == 7] == [shared]
    assert result[3] == Hit(9, document(9), pytest.approx(score(2, 1)), "summary")
    assert result[4] == Hit(11, document(11), pytest.approx(score(2)), "summary")
    assert result[5] == Hit(10, document(10), pytest.approx(score(3)), "lexical")


def test_fuse_rrf_order():
    primary = [hit(1, "dense")]
    others = {
        "lexical": [hit(10, "lexical"), hit(11, "lexical"), hit(12, "lexical")],
        "summary": [hit(12, "summary"), hit(13, "summary")],
    }

    result = fuse(primary, others)

    assert [item.content_id for item in result] == [1, 12, 10, 11, 13]
    assert result[1:] == [
        Hit(12, document(12), pytest.approx(score(3, 1)), "summary"),
        Hit(10, document(10), pytest.approx(score(1)), "lexical"),
        Hit(11, document(11), pytest.approx(score(2)), "lexical"),
        Hit(13, document(13), pytest.approx(score(2)), "summary"),
    ]
    assert result[3].content_id < result[4].content_id


def test_fuse_without_other_channels_is_primary():
    first, second = hit(1, "dense"), hit(2, "dense")
    primary = [first, second, first]

    assert fuse(primary, {}) == [first, second]
    assert fuse(primary, {"lexical": [], "summary": []}) == [first, second]
    assert fuse(primary, {"lexical": [hit(3, "lexical")]}, extra=0) == [first, second]


def test_fuse_ties_keep_first_channel():
    first_document, second_document = uuid.uuid4(), uuid.uuid4()
    primary = [hit(1, "dense")]
    others = {
        "lexical": [Hit(7, first_document, 1.0, "lexical"), hit(8, "lexical")],
        "summary": [Hit(7, second_document, 1.0, "summary"), hit(9, "summary")],
    }

    result = fuse(primary, others)

    assert [item.content_id for item in result] == [1, 7, 8, 9]
    assert result[1] == Hit(7, first_document, pytest.approx(score(1, 1)), "lexical")
    assert [item.channel for item in result[2:]] == ["lexical", "summary"]

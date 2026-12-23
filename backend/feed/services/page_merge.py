"""Merging of pages read from several sorted sets into one page of a feed."""

from collections.abc import Iterable

from feed.schemas.feed_position import FeedPosition


def merge_pages(
    pages: Iterable[Iterable[FeedPosition]], before: FeedPosition | None, count: int
) -> list[FeedPosition]:
    """Return up to `count` newest distinct positions of all pages that are older than `before`."""
    distinct = {position for page in pages for position in page}
    older = (position for position in distinct if before is None or position < before)
    return sorted(older, reverse=True)[:count]

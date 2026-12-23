"""Reading the feed of one user."""

import logging
from dataclasses import dataclass

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.posts import Post
from feed.repositories import feed_cache, follows, posts, redis_keys
from feed.schemas.feed_position import FeedPosition
from feed.services.cursor import decode_cursor, encode_cursor
from feed.services.page_merge import merge_pages

# Larger than any page, so that one round is enough unless many entries are hidden
SCAN_BATCH_ENTRIES = 100

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FeedPage:
    posts: list[Post]
    next_cursor: str | None


async def read_feed(
    session: AsyncSession,
    redis: Redis,
    user_id: int,
    cursor: str | None,
    limit: int,
    big_author_threshold: int,
) -> FeedPage:
    before = None if cursor is None else decode_cursor(cursor)
    # One post over the limit tells whether there is a next page
    wanted = limit + 1
    try:
        found = await _read_prepared(session, redis, user_id, before, wanted, big_author_threshold)
    except RedisError as error:
        logger.warning("feed read from the database user_id=%s error=%r", user_id, error)
        found = await posts.list_feed(session, user_id, wanted, before=before)

    page = found[:limit]
    next_cursor = None
    if len(found) > limit:
        next_cursor = encode_cursor(FeedPosition.of(page[-1].created_at, page[-1].id))
    return FeedPage(page, next_cursor)


async def _read_prepared(
    session: AsyncSession,
    redis: Redis,
    user_id: int,
    before: FeedPosition | None,
    wanted: int,
    big_author_threshold: int,
) -> list[Post]:
    if await feed_cache.is_feed_built(redis, user_id):
        await feed_cache.prolong_user_feed(redis, user_id)
    else:
        await _rebuild_user_feed(session, redis, user_id, big_author_threshold)

    big_author_ids = await follows.list_big_followed_author_ids(
        session, user_id, big_author_threshold
    )
    category_ids = await follows.list_followed_category_ids(session, user_id)
    await _load_sources(session, redis, big_author_ids, category_ids)
    keys = [
        redis_keys.user_feed(user_id),
        *(redis_keys.author_source(author_id) for author_id in big_author_ids),
        *(redis_keys.category_source(category_id) for category_id in category_ids),
    ]

    found: list[Post] = []
    position = before
    while len(found) < wanted:
        pages = await feed_cache.read_ranges_below(redis, keys, position, SCAN_BATCH_ENTRIES)
        batch = merge_pages(pages, position, SCAN_BATCH_ENTRIES)
        if not batch:
            break
        post_ids = [entry.post_id for entry in batch]
        # Deleted posts and posts of sources the user left are not returned here
        found += await posts.list_feed(session, user_id, len(post_ids), post_ids=post_ids)
        if len(batch) < SCAN_BATCH_ENTRIES:
            break
        position = batch[-1]
    return found[:wanted]


async def _rebuild_user_feed(
    session: AsyncSession, redis: Redis, user_id: int, big_author_threshold: int
) -> None:
    # Marked active before the query: a post published meanwhile is added by the worker
    await feed_cache.mark_user_active(redis, user_id)
    positions = await posts.list_latest_of_small_followed_authors(
        session, user_id, big_author_threshold, feed_cache.FEED_MAX_ENTRIES
    )
    await feed_cache.add_to_user_feeds(redis, [user_id], positions)
    await feed_cache.mark_feed_built(redis, user_id)
    await feed_cache.prolong_user_feed(redis, user_id)


async def _load_sources(
    session: AsyncSession, redis: Redis, author_ids: list[int], category_ids: list[int]
) -> None:
    """Fill the shared sets that are missing, for example after Redis was emptied."""
    authors = {redis_keys.author_source(author_id): author_id for author_id in author_ids}
    categories = {redis_keys.category_source(item): item for item in category_ids}
    for key in await feed_cache.find_unloaded_sources(redis, [*authors, *categories]):
        if key in authors:
            positions = await posts.list_latest_of_author(
                session, authors[key], feed_cache.FEED_MAX_ENTRIES
            )
        else:
            positions = await posts.list_latest_of_category(
                session, categories[key], feed_cache.FEED_MAX_ENTRIES
            )
        await feed_cache.add_positions(redis, [key], positions)
        await feed_cache.mark_source_loaded(redis, key)

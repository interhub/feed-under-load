"""Reading the feed of one user."""

import asyncio
import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.posts import Post
from feed.repositories import feed_cache, follows, posts, redis_keys
from feed.repositories.follows import PullSource
from feed.schemas.feed_position import FeedPosition
from feed.schemas.follows import TargetType
from feed.services.cursor import decode_cursor
from feed.services.page_merge import merge_pages
from feed.services.post_page import PostPage, cut_page

# Larger than any page, so that one round is enough unless many entries are hidden
SCAN_BATCH_ENTRIES = 100
# The Redis part of a read. The PostgreSQL fallback after it is cut at 0.7 s by the request
# query limit, so both fit the 1.3 s deadline of the whole feed request
PREPARED_READ_DEADLINE_SECONDS = 0.6
# Намеренно: a read merges at most this many shared sets, newest follows first. Every set is
# one more Redis range per page, so a reader of thousands of big sources would make each page
# cost thousands of commands; posts of older pull sources beyond the cap are not shown here.
PULL_SOURCES_PER_READ = 200

logger = logging.getLogger(__name__)


async def read_feed(
    session: AsyncSession, redis: Redis, user_id: int, cursor: str | None, limit: int
) -> PostPage:
    before = None if cursor is None else decode_cursor(cursor)
    wanted = limit + 1
    try:
        async with asyncio.timeout(PREPARED_READ_DEADLINE_SECONDS):
            found = await _read_prepared(session, redis, user_id, before, wanted)
    except (TimeoutError, RedisError) as error:
        logger.warning("feed read from the database user_id=%s error=%r", user_id, error)
        # The deadline may have cut a query short; start the fallback on a clean transaction
        await session.rollback()
        found = await posts.list_feed(session, user_id, wanted, before=before)

    return cut_page(found, limit)


async def _read_prepared(
    session: AsyncSession, redis: Redis, user_id: int, before: FeedPosition | None, wanted: int
) -> list[Post]:
    if await feed_cache.is_feed_built(redis, user_id):
        await feed_cache.prolong_user_feed(redis, user_id)
    elif not await _rebuild_user_feed(session, redis, user_id):
        # An unfollow dropped the feed during the rebuild; the next read builds it again
        return await posts.list_feed(session, user_id, wanted, before=before)

    sources = await follows.list_pull_sources(session, user_id, PULL_SOURCES_PER_READ)
    source_keys = {_source_key(source): source for source in sources}
    await _load_sources(session, redis, source_keys)
    keys = [redis_keys.user_feed(user_id), *source_keys]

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


async def _rebuild_user_feed(session: AsyncSession, redis: Redis, user_id: int) -> bool:
    """Fill the personal feed from PostgreSQL; False when it was dropped meanwhile."""
    generation = await feed_cache.begin_feed_rebuild(redis, user_id)
    positions = await posts.list_latest_of_push_followed_authors(
        session, user_id, feed_cache.FEED_MAX_ENTRIES
    )
    return await feed_cache.finish_feed_rebuild(redis, user_id, generation, positions)


def _source_key(source: PullSource) -> str:
    if source.target_type is TargetType.AUTHOR:
        return redis_keys.author_source(source.target_id)
    return redis_keys.category_source(source.target_id)


async def _load_sources(
    session: AsyncSession, redis: Redis, source_keys: dict[str, PullSource]
) -> None:
    """Fill the shared sets that are missing, for example after Redis was emptied."""
    for key in await feed_cache.find_unloaded_sources(redis, list(source_keys)):
        source = source_keys[key]
        if source.target_type is TargetType.AUTHOR:
            positions = await posts.list_latest_of_author(
                session, source.target_id, feed_cache.FEED_MAX_ENTRIES
            )
        else:
            positions = await posts.list_latest_of_category(
                session, source.target_id, feed_cache.FEED_MAX_ENTRIES
            )
        await feed_cache.add_positions(redis, [key], positions)
        await feed_cache.mark_source_loaded(redis, key)

"""Reading the feed of one user."""

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.posts import Post
from feed.repositories import feed_cache, follows, posts, redis_keys
from feed.repositories.feed_cache import CachedSet, SetWindow
from feed.repositories.follows import PullSource
from feed.repositories.posts import FeedSources
from feed.schemas.common import MAX_DATABASE_ID
from feed.schemas.feed_position import MAX_PUBLISHED_AT_MICROS, FeedPosition
from feed.schemas.follows import TargetType
from feed.services.cursor import decode_cursor
from feed.services.page_merge import merge_pages
from feed.services.post_page import PostPage, cut_page

# Larger than any page, so that one round is enough unless many entries are hidden
SCAN_BATCH_ENTRIES = 100
# The Redis part of a read. The PostgreSQL query after it is cut at 0.7 s by the request
# query limit, so both fit the 1.3 s deadline of the whole feed request
PREPARED_READ_DEADLINE_SECONDS = 0.6
# Intentional: a read shows at most this many pull sources, newest follows first, and the
# PostgreSQL part of the read uses the same ones, so pages above and below the floor agree.
# Every set is one more Redis range per page, so a reader of thousands of big sources would
# make each page cost thousands of commands; a reader with more pull sources sees the posts
# of the 200 most recently followed.
PULL_SOURCES_PER_READ = 200
# The floor when Redis can vouch for nothing: the whole page comes from PostgreSQL
ABOVE_EVERY_POST = FeedPosition(MAX_PUBLISHED_AT_MICROS, MAX_DATABASE_ID)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RedisPart:
    """Posts read through the sorted sets, newest first."""

    posts: list[Post]
    # Older posts than this may be missing from the sets; None when no set lacks any
    floor: FeedPosition | None


async def read_feed(
    session: AsyncSession, redis: Redis, user_id: int, cursor: str | None, limit: int
) -> PostPage:
    before = None if cursor is None else decode_cursor(cursor)
    wanted = limit + 1
    pull_sources: list[PullSource] | None = None
    try:
        async with asyncio.timeout(PREPARED_READ_DEADLINE_SECONDS):
            pull_sources = await follows.list_pull_sources(session, user_id, PULL_SOURCES_PER_READ)
            redis_part = await _read_prepared(session, redis, user_id, pull_sources, before, wanted)
    except (TimeoutError, RedisError) as error:
        logger.warning("feed read from the database user_id=%s error=%r", user_id, error)
        # The deadline may have cut a query short; start the fallback on a clean transaction
        await session.rollback()
        if pull_sources is None:
            pull_sources = await follows.list_pull_sources(session, user_id, PULL_SOURCES_PER_READ)
        redis_part = RedisPart([], ABOVE_EVERY_POST)

    found = redis_part.posts
    if redis_part.floor is not None and len(found) < wanted:
        found += await posts.list_feed(
            session,
            user_id,
            _feed_sources(pull_sources),
            wanted - len(found),
            before=database_start(before, redis_part.floor),
        )
    return cut_page(found, limit)


def database_start(before: FeedPosition | None, floor: FeedPosition) -> FeedPosition:
    """PostgreSQL continues below the cursor or below the floor, whichever is older."""
    if before is None:
        return floor
    return min(before, floor)


def raise_floor(floor: FeedPosition | None, windows: Sequence[SetWindow]) -> FeedPosition | None:
    """The newest oldest entry among the sets that may lack older posts of their sources."""
    bounds = [_lower_bound(window) for window in windows if not _is_whole(window)]
    if floor is not None:
        bounds.append(floor)
    return max(bounds, default=None)


def drop_below_floor(found: list[Post], floor: FeedPosition | None) -> list[Post]:
    """Posts that the sets still vouch for under a floor raised by a later round."""
    if floor is None:
        return found
    return [post for post in found if FeedPosition.of(post.created_at, post.id) >= floor]


def _is_whole(window: SetWindow) -> bool:
    # A set filled from PostgreSQL and never trimmed holds every post of its sources
    return window.filled and window.size < feed_cache.FEED_MAX_ENTRIES


def _lower_bound(window: SetWindow) -> FeedPosition:
    if window.oldest is None:
        return ABOVE_EVERY_POST
    return window.oldest


async def _read_prepared(
    session: AsyncSession,
    redis: Redis,
    user_id: int,
    pull_sources: list[PullSource],
    before: FeedPosition | None,
    wanted: int,
) -> RedisPart:
    if await feed_cache.is_feed_built(redis, user_id):
        await feed_cache.prolong_user_feed(redis, user_id)
    elif not await _rebuild_user_feed(session, redis, user_id):
        # An unfollow dropped the feed during the rebuild; the next read builds it again
        return RedisPart([], ABOVE_EVERY_POST)

    source_keys = {_source_key(source): source for source in pull_sources}
    await _load_sources(session, redis, source_keys)
    cached_sets = [
        CachedSet(redis_keys.user_feed(user_id), redis_keys.built_feed(user_id)),
        *(CachedSet(key, redis_keys.loaded_source(key)) for key in source_keys),
    ]
    sources = _feed_sources(pull_sources)

    found: list[Post] = []
    position = before
    floor: FeedPosition | None = None
    while len(found) < wanted:
        windows = await feed_cache.read_windows(redis, cached_sets, position, SCAN_BATCH_ENTRIES)
        floor = raise_floor(floor, windows)
        # Intentional: a set can lose its fill mark between rounds, so a later round may raise
        # the floor. Posts of earlier rounds below it are dropped and PostgreSQL reads them again
        # from the new floor: the page gets no repeat, and a floor fixed at the first round would
        # skip the posts of a set emptied in between.
        found = drop_below_floor(found, floor)
        batch = merge_pages([window.positions for window in windows], position, SCAN_BATCH_ENTRIES)
        vouched = [entry for entry in batch if floor is None or entry >= floor]
        if vouched:
            post_ids = [entry.post_id for entry in vouched]
            # Deleted posts and posts of sources the user left are not returned here
            found += await posts.list_feed_posts(session, user_id, sources, post_ids)
        if len(vouched) < SCAN_BATCH_ENTRIES:
            break
        position = batch[-1]
    return RedisPart(found[:wanted], floor)


async def _rebuild_user_feed(session: AsyncSession, redis: Redis, user_id: int) -> bool:
    """Fill the personal feed from PostgreSQL; False when it was dropped meanwhile."""
    generation = await feed_cache.begin_feed_rebuild(redis, user_id)
    positions = await posts.list_latest_of_push_followed_authors(
        session, user_id, feed_cache.FEED_MAX_ENTRIES
    )
    return await feed_cache.finish_feed_rebuild(redis, user_id, generation, positions)


def _feed_sources(pull_sources: list[PullSource]) -> FeedSources:
    return FeedSources(
        pull_author_ids=[
            source.target_id for source in pull_sources if source.target_type is TargetType.AUTHOR
        ],
        category_ids=[
            source.target_id for source in pull_sources if source.target_type is TargetType.CATEGORY
        ],
    )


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

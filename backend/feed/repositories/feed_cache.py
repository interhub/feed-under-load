"""Sorted sets of post ids, scored by publication time."""

import asyncio
from collections.abc import Awaitable, Collection, Sequence
from dataclasses import dataclass

from redis.asyncio import Redis
from redis.asyncio.client import Pipeline
from redis.exceptions import TimeoutError as RedisTimeoutError

from feed.repositories import redis_keys
from feed.schemas.feed_position import FeedPosition

FEED_MAX_ENTRIES = 1000
ACTIVE_USER_TTL_SECONDS = 30 * 24 * 60 * 60
# A shared set is reloaded from PostgreSQL at least this often
LOADED_SOURCE_TTL_SECONDS = 60 * 60
# Shorter than the Redis budget of a feed read
COMMANDS_DEADLINE_SECONDS = 0.5
# Equal scores are ordered by member text, so ids are padded to sort as numbers
MEMBER_ID_DIGITS = 20
# Generation a feed has before its first unfollow
FIRST_FEED_GENERATION = "0"
# Writes a rebuilt feed and its "built" mark only if no unfollow dropped the feed since the
# rebuild began. Entries are added to the set, so posts the fan-out put there meanwhile stay.
# The activity mark is set again, and last: a feed marked built without it would get no new posts,
# and it must not expire before the "built" mark.
# KEYS: feed, "built" mark, generation, activity mark. ARGV: generation read at the start,
# TTL, size limit, generation of a new feed, then score and member of every entry.
REBUILD_FEED_SCRIPT = """
if (redis.call('GET', KEYS[3]) or ARGV[4]) ~= ARGV[1] then
    return 0
end
for index = 5, #ARGV, 2 do
    redis.call('ZADD', KEYS[1], ARGV[index], ARGV[index + 1])
end
redis.call('ZREMRANGEBYRANK', KEYS[1], 0, -tonumber(ARGV[3]) - 1)
redis.call('EXPIRE', KEYS[1], ARGV[2])
redis.call('SET', KEYS[2], 1, 'EX', ARGV[2])
redis.call('SET', KEYS[4], 1, 'EX', ARGV[2])
return 1
"""
# Drops a post from shared sets. A set left below its size limit loses its "loaded" mark in the
# same step: older posts trimmed away earlier may now fit and only PostgreSQL has them, so no
# read may see the shorter set still marked whole.
# KEYS: every set followed by its "loaded" mark. ARGV: member, size limit.
REMOVE_POST_SCRIPT = """
for index = 1, #KEYS, 2 do
    redis.call('ZREM', KEYS[index], ARGV[1])
    if redis.call('ZCARD', KEYS[index]) < tonumber(ARGV[2]) then
        redis.call('DEL', KEYS[index + 1])
    end
end
return 1
"""


async def _within_deadline[Reply](pending: Awaitable[Reply]) -> Reply:
    try:
        async with asyncio.timeout(COMMANDS_DEADLINE_SECONDS):
            return await pending
    except TimeoutError as error:
        raise RedisTimeoutError("Redis commands exceeded the deadline") from error


async def _execute(pipeline: Pipeline) -> list[object]:
    results: list[object] = await _within_deadline(pipeline.execute())
    return results


async def add_positions(
    redis: Redis, keys: Sequence[str], positions: Collection[FeedPosition]
) -> None:
    """Add posts to every shared set and keep only the newest entries of each."""
    if not keys or not positions:
        return
    async with redis.pipeline(transaction=False) as pipeline:
        for key in keys:
            _queue_add(pipeline, key, positions)
        await _execute(pipeline)


async def add_to_user_feeds(
    redis: Redis, user_ids: Sequence[int], positions: Collection[FeedPosition]
) -> None:
    """Add posts to personal feeds; a feed lives as long as the activity of its user."""
    if not user_ids or not positions:
        return
    async with redis.pipeline(transaction=False) as pipeline:
        for user_id in user_ids:
            key = redis_keys.user_feed(user_id)
            _queue_add(pipeline, key, positions)
            pipeline.expire(key, ACTIVE_USER_TTL_SECONDS)
        await _execute(pipeline)


def _queue_add(pipeline: Pipeline, key: str, positions: Collection[FeedPosition]) -> None:
    members = {_member(position.post_id): position.published_at_micros for position in positions}
    pipeline.zadd(key, members)
    pipeline.zremrangebyrank(key, 0, -FEED_MAX_ENTRIES - 1)


async def remove_post(redis: Redis, keys: Sequence[str], post_id: int) -> None:
    """Drop the post from shared sets; a set left below its limit is reloaded on the next read."""
    if not keys:
        return
    script_keys = [name for key in keys for name in (key, redis_keys.loaded_source(key))]
    script = redis.register_script(REMOVE_POST_SCRIPT)
    await _within_deadline(script(keys=script_keys, args=[_member(post_id), FEED_MAX_ENTRIES]))


def _member(post_id: int) -> str:
    return f"{post_id:0{MEMBER_ID_DIGITS}d}"


def _as_int(reply: object) -> int:
    assert isinstance(reply, int)
    return reply


async def forget_user_feed(redis: Redis, user_id: int) -> None:
    """Drop the personal feed so that the next read builds it again from PostgreSQL.

    The new generation stops a rebuild that began before from writing its stale result.
    """
    generation_key = redis_keys.feed_generation(user_id)
    async with redis.pipeline(transaction=True) as pipeline:
        pipeline.incr(generation_key)
        pipeline.expire(generation_key, ACTIVE_USER_TTL_SECONDS)
        pipeline.delete(redis_keys.user_feed(user_id), redis_keys.built_feed(user_id))
        await _execute(pipeline)


async def begin_feed_rebuild(redis: Redis, user_id: int) -> str:
    """Mark the user active and return the feed generation the rebuild is based on.

    Marked active before the database query: a post published meanwhile is added by the worker.
    """
    async with redis.pipeline(transaction=False) as pipeline:
        pipeline.set(redis_keys.active_user(user_id), 1, ex=ACTIVE_USER_TTL_SECONDS)
        pipeline.get(redis_keys.feed_generation(user_id))
        replies = await _execute(pipeline)
    generation = replies[1]
    if generation is None:
        return FIRST_FEED_GENERATION
    assert isinstance(generation, str)
    return generation


async def finish_feed_rebuild(
    redis: Redis, user_id: int, generation: str, positions: Collection[FeedPosition]
) -> bool:
    """Write the rebuilt feed with its "built" mark; False when an unfollow came in between."""
    entries: list[str | int] = []
    for position in positions:
        entries += [position.published_at_micros, _member(position.post_id)]
    keys = [
        redis_keys.user_feed(user_id),
        redis_keys.built_feed(user_id),
        redis_keys.feed_generation(user_id),
        redis_keys.active_user(user_id),
    ]
    arguments = [
        generation,
        ACTIVE_USER_TTL_SECONDS,
        FEED_MAX_ENTRIES,
        FIRST_FEED_GENERATION,
        *entries,
    ]
    script = redis.register_script(REBUILD_FEED_SCRIPT)
    written = await _within_deadline(script(keys=keys, args=arguments))
    return bool(written)


@dataclass(frozen=True)
class CachedSet:
    """A sorted set and the mark that tells it was filled from PostgreSQL."""

    key: str
    filled_mark_key: str


@dataclass(frozen=True)
class SetWindow:
    """Entries of one set at and below a position, and what tells whether the set is whole."""

    positions: list[FeedPosition]
    size: int
    oldest: FeedPosition | None
    filled: bool


async def read_windows(
    redis: Redis, cached_sets: Sequence[CachedSet], before: FeedPosition | None, count: int
) -> list[SetWindow]:
    """Read from every set the entries at the score of `before` and up to `count` below it.

    Sizes, oldest entries and fill marks come from the same transaction as the entries, so a
    trim by the fan-out cannot fall between them.
    """
    if not cached_sets:
        return []
    async with redis.pipeline(transaction=True) as pipeline:
        for cached_set in cached_sets:
            _queue_ranges_below(pipeline, cached_set.key, before, count)
            pipeline.zcard(cached_set.key)
            pipeline.zrange(cached_set.key, 0, 0, withscores=True)
            pipeline.exists(cached_set.filled_mark_key)
        replies = await _execute(pipeline)
    range_count = 1 if before is None else 2
    replies_per_set = range_count + 3
    return [
        _read_window(replies[start : start + replies_per_set], range_count)
        for start in range(0, len(replies), replies_per_set)
    ]


def _read_window(replies: list[object], range_count: int) -> SetWindow:
    ranges, (size, oldest, filled) = replies[:range_count], replies[range_count:]
    oldest_positions = _read_positions(oldest)
    return SetWindow(
        positions=[position for reply in ranges for position in _read_positions(reply)],
        size=_as_int(size),
        oldest=oldest_positions[0] if oldest_positions else None,
        filled=bool(_as_int(filled)),
    )


def _queue_ranges_below(
    pipeline: Pipeline, key: str, before: FeedPosition | None, count: int
) -> None:
    upper = "+inf"
    if before is not None:
        score = before.published_at_micros
        pipeline.zrange(key, score, score, desc=True, byscore=True, withscores=True)
        upper = f"({score}"
    pipeline.zrange(
        key, upper, "-inf", desc=True, byscore=True, offset=0, num=count, withscores=True
    )


def _read_positions(reply: object) -> list[FeedPosition]:
    assert isinstance(reply, list)
    return [FeedPosition(int(score), int(member)) for member, score in reply]


async def is_feed_built(redis: Redis, user_id: int) -> bool:
    return bool(await redis.exists(redis_keys.built_feed(user_id)))


async def mark_user_active(redis: Redis, user_id: int) -> None:
    await redis.set(redis_keys.active_user(user_id), 1, ex=ACTIVE_USER_TTL_SECONDS)


async def prolong_user_feed(redis: Redis, user_id: int) -> None:
    async with redis.pipeline(transaction=False) as pipeline:
        # The activity mark goes last: it must not expire before the "built" mark
        for key in (
            redis_keys.built_feed(user_id),
            redis_keys.user_feed(user_id),
            redis_keys.active_user(user_id),
        ):
            pipeline.expire(key, ACTIVE_USER_TTL_SECONDS)
        await _execute(pipeline)


async def filter_active_users(redis: Redis, user_ids: Sequence[int]) -> list[int]:
    if not user_ids:
        return []
    marks = await redis.mget([redis_keys.active_user(user_id) for user_id in user_ids])
    return [user_id for user_id, mark in zip(user_ids, marks, strict=True) if mark is not None]


async def find_unloaded_sources(redis: Redis, source_keys: Sequence[str]) -> list[str]:
    if not source_keys:
        return []
    marks = await redis.mget([redis_keys.loaded_source(key) for key in source_keys])
    return [key for key, mark in zip(source_keys, marks, strict=True) if mark is None]


async def fill_source(redis: Redis, source_key: str, positions: Collection[FeedPosition]) -> None:
    """Add the posts read from PostgreSQL and mark the shared set loaded in one transaction.

    A post removed between the two steps would leave a shorter set marked whole.
    """
    async with redis.pipeline(transaction=True) as pipeline:
        if positions:
            _queue_add(pipeline, source_key, positions)
        pipeline.set(redis_keys.loaded_source(source_key), 1, ex=LOADED_SOURCE_TTL_SECONDS)
        await _execute(pipeline)

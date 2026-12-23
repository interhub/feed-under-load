"""Sorted sets of post ids, scored by publication time."""

import asyncio
from collections.abc import Collection, Sequence

from redis.asyncio import Redis
from redis.asyncio.client import Pipeline
from redis.exceptions import TimeoutError as RedisTimeoutError

from feed.repositories import redis_keys
from feed.schemas.feed_position import FeedPosition

FEED_MAX_ENTRIES = 1000
ACTIVE_USER_TTL_SECONDS = 30 * 24 * 60 * 60
COMMANDS_DEADLINE_SECONDS = 1.0
# Equal scores are ordered by member text, so ids are padded to sort as numbers
MEMBER_ID_DIGITS = 20


async def _execute(pipeline: Pipeline) -> list[object]:
    try:
        async with asyncio.timeout(COMMANDS_DEADLINE_SECONDS):
            results: list[object] = await pipeline.execute()
    except TimeoutError as error:
        raise RedisTimeoutError("Redis commands exceeded the deadline") from error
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
    members = {
        f"{position.post_id:0{MEMBER_ID_DIGITS}d}": position.published_at_micros
        for position in positions
    }
    pipeline.zadd(key, members)
    pipeline.zremrangebyrank(key, 0, -FEED_MAX_ENTRIES - 1)


async def remove_post(redis: Redis, keys: Sequence[str], post_id: int) -> None:
    async with redis.pipeline(transaction=False) as pipeline:
        for key in keys:
            pipeline.zrem(key, f"{post_id:0{MEMBER_ID_DIGITS}d}")
        await _execute(pipeline)


async def read_ranges_below(
    redis: Redis, keys: Sequence[str], before: FeedPosition | None, count: int
) -> list[list[FeedPosition]]:
    """Read from every set the entries at the score of `before` and up to `count` below it."""
    if not keys:
        return []
    async with redis.pipeline(transaction=False) as pipeline:
        for key in keys:
            _queue_ranges_below(pipeline, key, before, count)
        replies = await _execute(pipeline)
    return [_read_positions(reply) for reply in replies]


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


async def mark_feed_built(redis: Redis, user_id: int) -> None:
    await redis.set(redis_keys.built_feed(user_id), 1, ex=ACTIVE_USER_TTL_SECONDS)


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


async def mark_source_loaded(redis: Redis, source_key: str) -> None:
    await redis.set(redis_keys.loaded_source(source_key), 1)

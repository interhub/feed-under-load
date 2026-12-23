"""Dropping a deleted post from the shared sets."""

from collections.abc import Awaitable

import pytest
from fastapi import FastAPI
from redis.asyncio import Redis

from feed.repositories import feed_cache, redis_keys
from feed.repositories.feed_cache import FEED_MAX_ENTRIES, CachedSet
from feed.schemas.feed_position import FeedPosition
from feed.services.feed import raise_floor

SOURCE_KEY = redis_keys.author_source(1)
MARK_KEY = redis_keys.loaded_source(SOURCE_KEY)
ABSENT_POST_ID = FEED_MAX_ENTRIES + 1


async def _full_loaded_set(redis: Redis) -> list[FeedPosition]:
    positions = [FeedPosition(number, number) for number in range(1, FEED_MAX_ENTRIES + 1)]
    await feed_cache.add_positions(redis, [SOURCE_KEY], positions)
    await feed_cache.mark_source_loaded(redis, SOURCE_KEY)
    return positions


async def test_read_between_removal_steps_never_sees_the_cut_set_whole(
    monkeypatch: pytest.MonkeyPatch, app: FastAPI
) -> None:
    redis: Redis = app.state.redis
    positions = await _full_loaded_set(redis)
    real_within_deadline = feed_cache._within_deadline
    floors_seen: list[FeedPosition | None] = []
    reading: list[bool] = []

    async def reply_then_read[Reply](pending: Awaitable[Reply]) -> Reply:
        reply = await real_within_deadline(pending)
        if not reading:
            reading.append(True)
            windows = await feed_cache.read_windows(
                redis, [CachedSet(SOURCE_KEY, MARK_KEY)], None, 1
            )
            reading.clear()
            floors_seen.append(raise_floor(None, windows))
        return reply

    monkeypatch.setattr(feed_cache, "_within_deadline", reply_then_read)

    await feed_cache.remove_post(redis, [SOURCE_KEY], positions[-1].post_id)

    assert floors_seen
    assert None not in floors_seen
    assert await redis.zcard(SOURCE_KEY) == FEED_MAX_ENTRIES - 1
    assert await redis.exists(MARK_KEY) == 0


async def test_set_still_at_its_limit_keeps_its_loaded_mark(app: FastAPI) -> None:
    redis: Redis = app.state.redis
    await _full_loaded_set(redis)

    await feed_cache.remove_post(redis, [SOURCE_KEY], ABSENT_POST_ID)

    assert await redis.zcard(SOURCE_KEY) == FEED_MAX_ENTRIES
    assert await redis.exists(MARK_KEY) == 1

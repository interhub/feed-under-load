import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import Factory, fanout_context, follow, insert_posts, personal_ids
from httpx import AsyncClient
from redis.exceptions import TimeoutError as RedisTimeoutError
from sqlalchemy.ext.asyncio import AsyncSession

from feed.repositories import posts, redis_keys
from feed.schemas.events import FollowPayload, PostPublishedPayload
from feed.schemas.feed_position import FeedPosition
from feed.schemas.follows import TargetType
from feed.services import fanout, follows
from feed.services.feed import read_feed

BASE_TIME = datetime(2026, 1, 1, tzinfo=UTC)
PAGE_SIZE = 20
# Long enough to outlast the Redis budget of a read, short enough for a test
REDIS_PAUSE_MS = 800
REDIS_BACK_WAIT_SECONDS = 3.0
FALLBACK_LOG_TEXT = "feed read from the database"
SLOW_REBUILD_QUERY_SECONDS = 0.05

RebuildStep = Callable[[], Awaitable[None]]


def _minutes(first: int, count: int) -> list[datetime]:
    return [BASE_TIME + timedelta(minutes=first + number) for number in range(count)]


async def _signed_in_follower(
    client: AsyncClient, world: World, session_factory: Factory
) -> list[int]:
    """The reader follows the author, has never read the feed and has no prepared feed."""
    post_ids = await insert_posts(session_factory, world.author_id, _minutes(0, 3))
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    return post_ids


def _run_after_rebuild_query(monkeypatch: pytest.MonkeyPatch, step: RebuildStep) -> None:
    """Run the step between the database query of a rebuild and its write to Redis."""
    real_query = posts.list_latest_of_push_followed_authors

    async def query_then_step(
        session: AsyncSession, follower_id: int, limit: int
    ) -> list[FeedPosition]:
        positions = await real_query(session, follower_id, limit)
        await step()
        return positions

    monkeypatch.setattr(posts, "list_latest_of_push_followed_authors", query_then_step)


async def _read_ids(app: FastAPI, user_id: int) -> list[int]:
    async with app.state.session_factory() as session:
        page = await read_feed(session, app.state.redis, user_id, None, PAGE_SIZE)
    return [post.id for post in page.posts]


async def _is_built(app: FastAPI, user_id: int) -> bool:
    return bool(await app.state.redis.exists(redis_keys.built_feed(user_id)))


async def test_rebuild_that_began_before_an_unfollow_leaves_no_stale_built_feed(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await _signed_in_follower(client, world, session_factory)

    async def unfollow_and_handle_its_event() -> None:
        async with session_factory() as session:
            await follows.unfollow(
                session,
                world.reader_id,
                TargetType.AUTHOR,
                world.author_id,
            )
        payload = FollowPayload(
            follower_id=world.reader_id, target_type=TargetType.AUTHOR, target_id=world.author_id
        )
        await fanout.forget_unfollowed(fanout_context(app), payload)

    with monkeypatch.context() as patch:
        _run_after_rebuild_query(patch, unfollow_and_handle_its_event)
        assert await _read_ids(app, world.reader_id) == []

    assert FALLBACK_LOG_TEXT not in caplog.text
    assert not await _is_built(app, world.reader_id)
    assert await personal_ids(app, world) == []
    assert await _read_ids(app, world.reader_id) == []
    assert await _is_built(app, world.reader_id)


async def test_two_rebuilds_at_once_build_the_feed_once(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    post_ids = await _signed_in_follower(client, world, session_factory)

    first_page, second_page = await asyncio.gather(
        _read_ids(app, world.reader_id), _read_ids(app, world.reader_id)
    )

    assert first_page == second_page == post_ids[::-1]
    assert await personal_ids(app, world) == post_ids[::-1]
    assert await _is_built(app, world.reader_id)


async def test_activity_mark_outlives_the_built_mark_after_a_rebuild(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _signed_in_follower(client, world, session_factory)

    async def slow_query() -> None:
        await asyncio.sleep(SLOW_REBUILD_QUERY_SECONDS)

    with monkeypatch.context() as patch:
        _run_after_rebuild_query(patch, slow_query)
        await _read_ids(app, world.reader_id)

    redis = app.state.redis
    built_expires_at = await redis.pexpiretime(redis_keys.built_feed(world.reader_id))
    active_expires_at = await redis.pexpiretime(redis_keys.active_user(world.reader_id))
    assert built_expires_at > 0
    assert active_expires_at >= built_expires_at


async def test_redis_emptied_during_a_rebuild_leaves_the_reader_active(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _signed_in_follower(client, world, session_factory)
    redis = app.state.redis

    async def empty_redis() -> None:
        await redis.flushdb()

    with monkeypatch.context() as patch:
        _run_after_rebuild_query(patch, empty_redis)
        await _read_ids(app, world.reader_id)

    assert await redis.exists(redis_keys.built_feed(world.reader_id)) == 1
    assert await redis.exists(redis_keys.active_user(world.reader_id)) == 1


async def test_unfollow_event_delivered_twice_leaves_the_feed_rebuildable(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    post_ids = await _signed_in_follower(client, world, session_factory)
    category_id = world.category_ids[0]
    await follow(client, "category", category_id)
    assert await _read_ids(app, world.reader_id) == post_ids[::-1]
    assert (await client.delete(f"/api/follows/category/{category_id}")).status_code == 204
    payload = FollowPayload(
        follower_id=world.reader_id, target_type=TargetType.CATEGORY, target_id=category_id
    )

    for _ in range(2):
        await fanout.forget_unfollowed(fanout_context(app), payload)

    assert await app.state.redis.get(redis_keys.feed_generation(world.reader_id)) == "2"
    assert not await _is_built(app, world.reader_id)
    assert await _read_ids(app, world.reader_id) == post_ids[::-1]
    assert await personal_ids(app, world) == post_ids[::-1]
    assert await _is_built(app, world.reader_id)


async def test_post_fanned_out_during_a_rebuild_stays_in_the_feed(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    post_ids = await _signed_in_follower(client, world, session_factory)
    new_post_ids: list[int] = []

    async def publish_and_spread_a_post() -> None:
        published_at = BASE_TIME + timedelta(minutes=10)
        new_post_ids.extend(await insert_posts(session_factory, world.author_id, [published_at]))
        payload = PostPublishedPayload(
            post_id=new_post_ids[0],
            author_id=world.author_id,
            category_ids=[],
            created_at=published_at,
        )
        await fanout.spread_post(fanout_context(app), payload)

    with monkeypatch.context() as patch:
        _run_after_rebuild_query(patch, publish_and_spread_a_post)
        ids = await _read_ids(app, world.reader_id)

    expected_ids = [*new_post_ids, *post_ids[::-1]]
    assert len(new_post_ids) == 1
    assert ids == expected_ids
    assert await personal_ids(app, world) == expected_ids
    assert await _is_built(app, world.reader_id)


async def _wait_for_redis_writes(app: FastAPI, user_id: int) -> None:
    deadline = time.perf_counter() + REDIS_BACK_WAIT_SECONDS
    while time.perf_counter() < deadline:
        try:
            await app.state.redis.set(redis_keys.active_user(user_id), 1)
        except RedisTimeoutError:
            continue
        return
    pytest.fail("Redis did not take writes again")


async def test_redis_stalled_at_the_rebuild_write_gives_the_database_answer(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    post_ids = await _signed_in_follower(client, world, session_factory)

    async def pause_redis() -> None:
        await app.state.redis.client_pause(REDIS_PAUSE_MS)

    with monkeypatch.context() as patch:
        _run_after_rebuild_query(patch, pause_redis)
        ids = await _read_ids(app, world.reader_id)
    await _wait_for_redis_writes(app, world.reader_id)

    assert ids == post_ids[::-1]
    assert FALLBACK_LOG_TEXT in caplog.text
    assert await _read_ids(app, world.reader_id) == post_ids[::-1]
    assert await personal_ids(app, world) == post_ids[::-1]

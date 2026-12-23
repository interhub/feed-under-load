from datetime import UTC, datetime, timedelta

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import (
    Factory,
    cached_ids,
    consume_all,
    drain,
    fanout_context,
    feed_ids,
    follow,
    personal_ids,
    relay_all,
    set_followers_count,
)
from helpers import publish
from httpx import AsyncClient
from sqlalchemy import insert
from sqlalchemy.exc import OperationalError

from feed.models.follows import AuthorFollow
from feed.models.users import User
from feed.repositories import event_stream, feed_cache, follows, redis_keys
from feed.schemas.events import FollowPayload, PostPublishedPayload
from feed.schemas.feed_position import FeedPosition
from feed.schemas.follows import TargetType
from feed.services import fanout
from feed.services.consumer import consume_once


async def _reader_follows_author(client: AsyncClient, app: FastAPI, world: World) -> None:
    """The reader is active (has read the feed) and follows the author."""
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await feed_ids(client)
    await drain(app)


async def _publish_as_author(client: AsyncClient, world: World, count: int = 1) -> list[int]:
    await sign_in(client, world.author_id)
    return [await publish(client, world.category_ids) for _ in range(count)]


async def _pending_count(app: FastAPI) -> int:
    reply = await app.state.redis.xpending(redis_keys.EVENT_STREAM, redis_keys.CONSUMER_GROUP)
    return int(reply["pending"])


@pytest.mark.parametrize(("followers_count", "is_copied"), [(10_000, True), (10_001, False)])
async def test_only_authors_up_to_the_threshold_are_copied_to_feeds(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    followers_count: int,
    is_copied: bool,
) -> None:
    await _reader_follows_author(client, app, world)
    await set_followers_count(session_factory, world.author_id, followers_count)

    [post_id] = await _publish_as_author(client, world)
    await drain(app)

    assert await personal_ids(app, world) == ([post_id] if is_copied else [])
    assert await cached_ids(app, redis_keys.author_source(world.author_id)) == [post_id]
    for category_id in world.category_ids:
        assert await cached_ids(app, redis_keys.category_source(category_id)) == [post_id]
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == [post_id]


async def test_inactive_follower_gets_the_feed_on_first_read(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)

    [post_id] = await _publish_as_author(client, world)
    await drain(app)

    assert await personal_ids(app, world) == []
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == [post_id]
    assert await personal_ids(app, world) == [post_id]
    ttl = await app.state.redis.ttl(redis_keys.active_user(world.reader_id))
    assert 29 * 24 * 60 * 60 < ttl <= 30 * 24 * 60 * 60


async def test_followers_beyond_one_batch_all_get_the_post(
    app: FastAPI, world: World, session_factory: Factory
) -> None:
    followers = [
        User(handle=f"f{number}", name="F", bio="F", avatar_url="https://a.test/f")
        for number in range(1005)
    ]
    async with session_factory() as session, session.begin():
        session.add_all(followers)
        await session.flush()
        await session.execute(
            insert(AuthorFollow),
            [{"follower_id": user.id, "author_id": world.author_id} for user in followers],
        )
    for user in followers:
        await feed_cache.mark_user_active(app.state.redis, user.id)

    await fanout.spread_post(
        fanout_context(app),
        PostPublishedPayload(
            post_id=1, author_id=world.author_id, category_ids=[], created_at=datetime.now(UTC)
        ),
    )

    for user in followers:
        assert await cached_ids(app, redis_keys.user_feed(user.id)) == [1]


async def test_a_set_keeps_the_newest_thousand_posts(app: FastAPI) -> None:
    now = datetime.now(UTC)
    positions = [
        FeedPosition.of(now + timedelta(seconds=number), number) for number in range(1, 1003)
    ]

    await feed_cache.add_positions(app.state.redis, ["feed:1"], positions[:1000])
    await feed_cache.add_positions(app.state.redis, ["feed:1"], positions[1000:])

    assert await cached_ids(app, "feed:1") == list(range(1002, 2, -1))


async def test_following_a_small_author_drops_the_prepared_feed(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    post_ids = await _publish_as_author(client, world, 25)
    await drain(app)
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == []

    await follow(client, "author", world.author_id)
    await drain(app)

    assert not await feed_cache.is_feed_built(app.state.redis, world.reader_id)
    assert await personal_ids(app, world) == []
    assert await feed_ids(client, limit=7) == post_ids[::-1]
    assert await personal_ids(app, world) == post_ids[::-1]


async def test_follow_event_delivered_twice_leaves_one_rebuilt_feed(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    post_ids = await _publish_as_author(client, world, 3)
    await drain(app)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    payload = FollowPayload(
        follower_id=world.reader_id, target_type=TargetType.AUTHOR, target_id=world.author_id
    )

    await fanout.backfill_follow(fanout_context(app), payload)
    await fanout.backfill_follow(fanout_context(app), payload)

    assert await feed_ids(client) == post_ids[::-1]
    assert await personal_ids(app, world) == post_ids[::-1]


async def test_following_a_big_author_keeps_the_prepared_feed(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    post_ids = await _publish_as_author(client, world, 2)
    await set_followers_count(session_factory, world.author_id, 20_000)
    await sign_in(client, world.reader_id)
    await feed_ids(client)

    await follow(client, "author", world.author_id)
    await drain(app)

    assert await feed_cache.is_feed_built(app.state.redis, world.reader_id)
    assert await personal_ids(app, world) == []
    assert await feed_ids(client) == post_ids[::-1]


async def test_the_same_event_delivered_twice_is_applied_once(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    await _reader_follows_author(client, app, world)
    [post_id] = await _publish_as_author(client, world)
    await relay_all(app)
    [*_, (_, fields)] = await app.state.redis.xrange(redis_keys.EVENT_STREAM)
    await consume_all(app)
    assert await personal_ids(app, world) == [post_id]

    await app.state.redis.zrem(redis_keys.user_feed(world.reader_id), f"{post_id:020d}")
    await app.state.redis.xadd(redis_keys.EVENT_STREAM, fields)
    handled = await consume_all(app)

    assert handled == 1
    assert await personal_ids(app, world) == []
    assert await _pending_count(app) == 0


@pytest.mark.parametrize("crash_point", ["during_fanout", "before_ack"])
async def test_event_of_a_crashed_worker_is_redelivered_and_processed_once(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    crash_point: str,
) -> None:
    await _reader_follows_author(client, app, world)
    [post_id] = await _publish_as_author(client, world)
    await relay_all(app)

    async def crash(*args: object) -> None:
        raise OperationalError("killed", None, Exception("killed"))

    with monkeypatch.context() as patch:
        if crash_point == "during_fanout":
            patch.setattr(follows, "list_follower_ids", crash)
        else:
            patch.setattr(event_stream, "acknowledge", crash)
        await consume_all(app, "dead-worker")
    assert await _pending_count(app) == 1

    handled = await consume_once(fanout_context(app), "new-worker", claim_idle_ms=0, block_ms=None)

    assert handled == 1
    assert await _pending_count(app) == 0
    assert await personal_ids(app, world) == [post_id]


@pytest.mark.parametrize(
    "fields",
    [
        {"junk": "1"},
        {"event_id": "no", "type": "post_published", "payload": "{}", "created_at": "now"},
        {
            "event_id": "0b7e6a52-3f0c-4b55-9d0b-4c2a0f1f9a11",
            "type": "post_published",
            "payload": "{broken",
            "created_at": "2026-12-23T10:00:00+00:00",
        },
    ],
)
async def test_unreadable_event_is_set_aside(app: FastAPI, fields: dict[str, str]) -> None:
    await app.state.redis.xadd(redis_keys.EVENT_STREAM, fields)

    await consume_all(app)

    assert await _pending_count(app) == 0
    assert await app.state.redis.xlen(redis_keys.DEAD_EVENT_STREAM) == 1


async def test_consumer_recreates_the_group_after_redis_is_emptied(app: FastAPI) -> None:
    context = fanout_context(app)

    assert await consume_once(context, "test", block_ms=None) == 0
    await app.state.redis.xadd(redis_keys.EVENT_STREAM, {"junk": "1"})

    assert await consume_once(context, "test", block_ms=None) == 1


async def _assert_feed_lives_as_long_as_activity(app: FastAPI, user_id: int) -> None:
    ttl = await app.state.redis.ttl(redis_keys.user_feed(user_id))
    assert feed_cache.ACTIVE_USER_TTL_SECONDS - 60 < ttl <= feed_cache.ACTIVE_USER_TTL_SECONDS


async def test_post_copied_to_a_never_reading_follower_expires(
    app: FastAPI, world: World, session_factory: Factory
) -> None:
    async with session_factory() as session, session.begin():
        await session.execute(
            insert(AuthorFollow),
            [{"follower_id": world.reader_id, "author_id": world.author_id}],
        )
    await feed_cache.mark_user_active(app.state.redis, world.reader_id)

    await fanout.spread_post(
        fanout_context(app),
        PostPublishedPayload(
            post_id=1, author_id=world.author_id, category_ids=[], created_at=datetime.now(UTC)
        ),
    )

    assert await personal_ids(app, world) == [1]
    await _assert_feed_lives_as_long_as_activity(app, world.reader_id)


async def test_post_copied_after_an_empty_first_read_expires(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == []
    await follow(client, "author", world.author_id)
    await drain(app)

    [post_id] = await _publish_as_author(client, world)
    await drain(app)

    assert await personal_ids(app, world) == [post_id]
    await _assert_feed_lives_as_long_as_activity(app, world.reader_id)


async def test_feed_rebuilt_after_a_follow_expires(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    post_ids = await _publish_as_author(client, world, 2)
    await drain(app)
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == []

    await follow(client, "author", world.author_id)
    await drain(app)
    assert await feed_ids(client) == post_ids[::-1]

    assert await personal_ids(app, world) == post_ids[::-1]
    await _assert_feed_lives_as_long_as_activity(app, world.reader_id)

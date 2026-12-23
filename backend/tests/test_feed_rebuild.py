from datetime import UTC, datetime, timedelta

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import (
    Factory,
    add_user,
    cached_ids,
    drain,
    fanout_context,
    feed_ids,
    follow,
    insert_posts,
    personal_ids,
)
from httpx import AsyncClient
from sqlalchemy import update

from feed.models.posts import Post
from feed.repositories import feed_cache, redis_keys
from feed.schemas.events import PostDeletedPayload
from feed.services import fanout

BASE_TIME = datetime(2026, 1, 1, tzinfo=UTC)


def _minutes(first: int, count: int) -> list[datetime]:
    return [BASE_TIME + timedelta(minutes=first + number) for number in range(count)]


async def test_unfollowing_a_prolific_author_brings_older_posts_back(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    prolific_id = await add_user(session_factory, "prolific")
    older = await insert_posts(session_factory, world.author_id, _minutes(0, 3))
    newer = await insert_posts(
        session_factory, prolific_id, _minutes(10, feed_cache.FEED_MAX_ENTRIES)
    )
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await follow(client, "author", prolific_id)
    await drain(app)
    assert await feed_ids(client, limit=50) == newer[::-1] + older[::-1]
    assert await personal_ids(app, world) == newer[::-1]

    assert (await client.delete(f"/api/follows/author/{prolific_id}")).status_code == 204
    await drain(app)

    assert await feed_ids(client) == older[::-1]


@pytest.mark.parametrize("target_type", ["author", "category"])
async def test_unfollow_drops_the_prepared_feed(
    app: FastAPI, client: AsyncClient, world: World, target_type: str
) -> None:
    target_id = world.author_id if target_type == "author" else world.category_ids[0]
    await sign_in(client, world.reader_id)
    await follow(client, target_type, target_id)
    await drain(app)
    await feed_ids(client)
    assert await app.state.redis.exists(redis_keys.built_feed(world.reader_id)) == 1

    assert (await client.delete(f"/api/follows/{target_type}/{target_id}")).status_code == 204
    await drain(app)

    keys = (redis_keys.built_feed(world.reader_id), redis_keys.user_feed(world.reader_id))
    assert await app.state.redis.exists(*keys) == 0


async def test_category_set_emptied_by_deletions_is_reloaded_from_the_database(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    category_id = world.category_ids[0]
    source_key = redis_keys.category_source(category_id)
    oldest = await insert_posts(session_factory, world.author_id, _minutes(0, 3), category_id)
    newest = await insert_posts(
        session_factory, world.author_id, _minutes(10, feed_cache.FEED_MAX_ENTRIES), category_id
    )
    await sign_in(client, world.reader_id)
    await follow(client, "category", category_id)
    assert await feed_ids(client, limit=50) == newest[::-1] + oldest[::-1]
    assert await cached_ids(app, source_key) == newest[::-1]

    async with session_factory() as session, session.begin():
        await session.execute(update(Post).where(Post.id.in_(newest)).values(deleted_at=BASE_TIME))
    context = fanout_context(app)
    for post_id in newest:
        payload = PostDeletedPayload(
            post_id=post_id, author_id=world.author_id, category_ids=[category_id]
        )
        await fanout.withdraw_post(context, payload)

    assert await feed_ids(client) == oldest[::-1]
    assert await cached_ids(app, source_key) == oldest[::-1]


async def test_loaded_mark_of_a_shared_set_expires(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    await sign_in(client, world.reader_id)
    await follow(client, "category", world.category_ids[0])

    await feed_ids(client)

    loaded_key = redis_keys.loaded_source(redis_keys.category_source(world.category_ids[0]))
    ttl_seconds = await app.state.redis.ttl(loaded_key)
    assert 0 < ttl_seconds <= feed_cache.LOADED_SOURCE_TTL_SECONDS == 3600

from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import (
    Factory,
    add_user,
    drain,
    feed_ids,
    follow,
    personal_ids,
    relay_all,
    set_followers_count,
)
from helpers import publish
from httpx import AsyncClient

from feed.models.users import User


async def _audience(factory: Factory, user_id: int) -> tuple[int, bool]:
    async with factory() as session:
        user = await session.get_one(User, user_id)
        return user.followers_count, user.pull_mode


async def _publish_as_author(client: AsyncClient, world: World) -> int:
    await sign_in(client, world.author_id)
    return await publish(client, world.category_ids)


async def test_author_falling_back_to_the_threshold_stays_in_pull_mode(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    fan_id = await add_user(session_factory, "fan")
    await set_followers_count(session_factory, world.author_id, 9_999)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await sign_in(client, fan_id)
    await follow(client, "author", world.author_id)
    await relay_all(app)
    assert await _audience(session_factory, world.author_id) == (10_001, True)
    pulled = await _publish_as_author(client, world)
    await drain(app)
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == [pulled]

    await sign_in(client, fan_id)
    assert (await client.delete(f"/api/follows/author/{world.author_id}")).status_code == 204
    later = await _publish_as_author(client, world)
    await drain(app)

    assert await _audience(session_factory, world.author_id) == (10_000, True)
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == [later, pulled]
    assert await personal_ids(app, world) == []


async def test_author_that_never_passed_the_threshold_is_copied_to_feeds(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await set_followers_count(session_factory, world.author_id, 9_999)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await feed_ids(client)

    post_id = await _publish_as_author(client, world)
    await drain(app)

    assert await _audience(session_factory, world.author_id) == (10_000, False)
    assert await personal_ids(app, world) == [post_id]
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == [post_id]


async def test_audience_that_passes_the_threshold_inside_one_relay_batch_turns_pull_mode_on(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    fan_id = await add_user(session_factory, "fan")
    await set_followers_count(session_factory, world.author_id, 9_999)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await sign_in(client, fan_id)
    await follow(client, "author", world.author_id)
    assert (await client.delete(f"/api/follows/author/{world.author_id}")).status_code == 204

    assert await relay_all(app) == 3

    assert await _audience(session_factory, world.author_id) == (10_000, True)

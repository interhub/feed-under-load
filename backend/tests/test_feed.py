import asyncio
import base64

import pytest
from conftest import World, build_client, sign_in
from fastapi import FastAPI
from feed_helpers import (
    Factory,
    consume_all,
    drain,
    feed_ids,
    follow,
    read_page,
    relay_all,
    set_followers_count,
)
from helpers import publish
from httpx import AsyncClient
from sqlalchemy import func, select, update

from feed.models.posts import Post
from feed.models.users import User


async def _publish_as_author(client: AsyncClient, world: World, count: int = 1) -> list[int]:
    await sign_in(client, world.author_id)
    return [await publish(client, world.category_ids) for _ in range(count)]


async def test_feed_requires_a_session(client: AsyncClient) -> None:
    assert (await client.get("/api/feed")).status_code == 401


@pytest.mark.parametrize(
    "params",
    [
        {"cursor": ""},
        {"cursor": "abc"},
        {"cursor": "не-base64"},
        {"cursor": base64.urlsafe_b64encode(b"1").decode()},
        {"cursor": base64.urlsafe_b64encode(b"-1:5").decode()},
        {"cursor": base64.urlsafe_b64encode(b"9" * 30 + b":5").decode()},
        {"cursor": base64.urlsafe_b64encode(b"1:0").decode()},
        {"cursor": base64.urlsafe_b64encode(b"\xff\xfe").decode()},
        {"limit": 0},
        {"limit": 51},
    ],
)
async def test_bad_page_parameters_are_refused(
    client: AsyncClient, world: World, params: dict[str, str | int]
) -> None:
    await sign_in(client, world.reader_id)

    assert (await client.get("/api/feed", params=params)).status_code == 422


async def test_item_has_the_shape_of_a_post_and_is_private(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    [post_id] = await _publish_as_author(client, world)
    await drain(app)
    await sign_in(client, world.reader_id)

    response = await client.get("/api/feed")
    post = (await client.get(f"/api/posts/{post_id}")).json()

    assert response.json() == {"items": [post], "next_cursor": None}
    assert response.headers["cache-control"] == "private, no-store"


async def test_post_matching_several_follows_appears_once(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    for category_id in world.category_ids:
        await follow(client, "category", category_id)
    await feed_ids(client)

    [post_id] = await _publish_as_author(client, world)
    await drain(app)
    await sign_in(client, world.reader_id)

    assert await feed_ids(client) == [post_id]


@pytest.mark.parametrize("followers_count", [1, 20_000])
@pytest.mark.parametrize("target_type", ["author", "category"])
async def test_unfollowed_source_disappears_on_the_next_read(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    target_type: str,
    followers_count: int,
) -> None:
    target_id = world.author_id if target_type == "author" else world.category_ids[0]
    await set_followers_count(session_factory, world.author_id, followers_count)
    await sign_in(client, world.reader_id)
    await follow(client, target_type, target_id)
    [post_id] = await _publish_as_author(client, world)
    await drain(app)
    await sign_in(client, world.reader_id)
    assert await feed_ids(client) == [post_id]

    assert (await client.delete(f"/api/follows/{target_type}/{target_id}")).status_code == 204

    assert await feed_ids(client) == []


@pytest.mark.parametrize("is_worker_done", [False, True])
async def test_deleted_post_disappears(
    app: FastAPI, client: AsyncClient, world: World, is_worker_done: bool
) -> None:
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await follow(client, "category", world.category_ids[0])
    kept, removed = await _publish_as_author(client, world, 2)
    await drain(app)
    assert (await client.delete(f"/api/posts/{removed}")).status_code == 204
    if is_worker_done:
        await drain(app)
    await sign_in(client, world.reader_id)

    assert await feed_ids(client) == [kept]


@pytest.mark.parametrize("followers_count", [1, 20_000])
async def test_cursor_is_stable_while_posts_arrive(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    followers_count: int,
) -> None:
    await set_followers_count(session_factory, world.author_id, followers_count)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    old_ids = await _publish_as_author(client, world, 5)
    await drain(app)
    await sign_in(client, world.reader_id)
    first = await read_page(client, limit=2)

    await _publish_as_author(client, world, 3)
    await drain(app)
    await sign_in(client, world.reader_id)
    second = await read_page(client, limit=2, cursor=first["next_cursor"])
    third = await read_page(client, limit=2, cursor=second["next_cursor"])

    pages = [[item["id"] for item in page["items"]] for page in (first, second, third)]
    assert pages == [old_ids[:2:-1], old_ids[2:0:-1], old_ids[:1]]
    assert third["next_cursor"] is None


@pytest.mark.parametrize("followers_count", [1, 20_000])
async def test_posts_with_one_timestamp_are_neither_skipped_nor_repeated(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
    followers_count: int,
) -> None:
    monkeypatch.setattr("feed.services.feed.SCAN_BATCH_ENTRIES", 2)
    await set_followers_count(session_factory, world.author_id, followers_count)
    post_ids = await _publish_as_author(client, world, 11)
    async with session_factory() as session, session.begin():
        moment = await session.scalar(select(func.now()))
        await session.execute(update(Post).values(created_at=moment))
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)

    assert await feed_ids(client, limit=1) == post_ids[::-1]


async def test_hidden_entries_do_not_cut_the_feed_short(
    app: FastAPI, client: AsyncClient, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("feed.services.feed.SCAN_BATCH_ENTRIES", 3)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    post_ids = await _publish_as_author(client, world, 10)
    await drain(app)
    await sign_in(client, world.reader_id)
    await feed_ids(client)
    await sign_in(client, world.author_id)
    for post_id in post_ids[2:]:
        await client.delete(f"/api/posts/{post_id}")
    await sign_in(client, world.reader_id)

    assert await feed_ids(client, limit=2) == post_ids[1::-1]


async def test_emptied_redis_is_rebuilt_from_the_database(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    async with session_factory() as session, session.begin():
        star = User(handle="star", name="Star", bio="S", avatar_url="https://a.test/s")
        session.add(star)
    await set_followers_count(session_factory, star.id, 20_000)
    [by_author] = await _publish_as_author(client, world)
    await sign_in(client, star.id)
    by_star = await publish(client, world.category_ids[1:])
    await sign_in(client, world.reader_id)
    by_category = by_author
    await follow(client, "author", star.id)
    await follow(client, "category", world.category_ids[0])
    await drain(app)
    assert await feed_ids(client) == [by_star, by_category]

    await app.state.redis.flushdb()

    assert await feed_ids(client) == [by_star, by_category]


@pytest.mark.usefixtures("patient_limits")
async def test_parallel_publications_and_follows_lose_and_double_nothing(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    followers = [
        User(handle=f"f{number}", name="F", bio="F", avatar_url="https://a.test/f")
        for number in range(50)
    ]
    async with session_factory() as session, session.begin():
        session.add_all(followers)
    readers = [build_client(app) for _ in followers]
    for reader, user in zip(readers, followers, strict=True):
        await sign_in(reader, user.id)
        await follow(reader, "category", world.category_ids[0])
        assert await feed_ids(reader) == []
    await sign_in(client, world.author_id)

    published, _ = await asyncio.gather(
        asyncio.gather(*(publish(client, world.category_ids) for _ in range(50))),
        asyncio.gather(*(follow(reader, "author", world.author_id) for reader in readers)),
    )
    await asyncio.gather(relay_all(app), relay_all(app))
    await asyncio.gather(consume_all(app, "first"), consume_all(app, "second"))

    expected = sorted(published)
    async with session_factory() as session:
        author = await session.get_one(User, world.author_id)
        assert author.followers_count == 50
    for reader, user in zip(readers, followers, strict=True):
        # A follow drops the prepared feed, so it is counted after the read rebuilt it
        ids = await feed_ids(reader, limit=50)
        cached = await app.state.redis.zcard(f"feed:{user.id}")
        assert (cached, sorted(ids)) == (50, expected)
        await reader.aclose()

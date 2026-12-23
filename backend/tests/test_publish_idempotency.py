import asyncio

import pytest
from conftest import World, sign_in
from helpers import count_rows, read_events
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.outbox import OutboxEvent
from feed.models.posts import Post

Factory = async_sessionmaker[AsyncSession]


async def _publish(
    client: AsyncClient, category_ids: list[int], key: str | None, text: str = "Hello"
) -> Response:
    return await client.post(
        "/api/posts",
        json={"text": text, "media_url": "https://a.test/1.jpg", "category_ids": category_ids},
        headers={} if key is None else {"Idempotency-Key": key},
    )


async def _read_keys(factory: Factory) -> list[str | None]:
    async with factory() as session:
        return list(await session.scalars(select(Post.idempotency_key).order_by(Post.id)))


async def test_publishing_without_a_key_creates_a_post_each_time(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)

    first = await _publish(client, world.category_ids, None)
    second = await _publish(client, world.category_ids, None)

    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json()["id"] != second.json()["id"]
    assert await _read_keys(session_factory) == [None, None]
    assert await count_rows(session_factory, OutboxEvent) == 2


async def test_repeated_key_returns_the_first_post_with_one_event(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)

    first = await _publish(client, world.category_ids, "retry-1")
    second = await _publish(client, list(reversed(world.category_ids)), "retry-1")

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json() == first.json()
    assert await count_rows(session_factory, Post) == 1
    [(_, payload)] = await read_events(session_factory)
    assert payload["post_id"] == first.json()["id"]
    assert payload["category_ids"] == world.category_ids


@pytest.mark.parametrize("change", ["text", "media_url", "category_ids"])
async def test_repeated_key_with_another_body_is_a_conflict(
    client: AsyncClient, world: World, session_factory: Factory, change: str
) -> None:
    await sign_in(client, world.author_id)
    body: dict[str, object] = {
        "text": "Hello",
        "media_url": "https://a.test/1.jpg",
        "category_ids": world.category_ids,
    }
    other = {
        "text": "Other",
        "media_url": "https://a.test/2.jpg",
        "category_ids": world.category_ids[:1],
    }
    headers = {"Idempotency-Key": "retry-1"}
    await client.post("/api/posts", json=body, headers=headers)

    response = await client.post("/api/posts", json=body | {change: other[change]}, headers=headers)

    assert response.status_code == 409
    assert await count_rows(session_factory, Post) == 1
    assert await count_rows(session_factory, OutboxEvent) == 1


async def test_concurrent_requests_with_one_key_create_one_post(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)

    responses = await asyncio.gather(
        _publish(client, world.category_ids, "retry-1"),
        _publish(client, world.category_ids, "retry-1"),
    )

    assert sorted(response.status_code for response in responses) == [200, 201]
    assert responses[0].json() == responses[1].json()
    assert await count_rows(session_factory, Post) == 1
    assert await count_rows(session_factory, OutboxEvent) == 1


async def test_keys_of_different_authors_are_independent(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)
    first = await _publish(client, world.category_ids, "retry-1")
    await sign_in(client, world.reader_id)

    second = await _publish(client, world.category_ids, "retry-1")

    assert (first.status_code, second.status_code) == (201, 201)
    assert second.json()["author"]["id"] == world.reader_id
    assert await _read_keys(session_factory) == ["retry-1", "retry-1"]
    assert await count_rows(session_factory, OutboxEvent) == 2


@pytest.mark.parametrize("key", ["", "a" * 65, "two words", "dot.key", "a/b"])
async def test_invalid_key_is_refused_and_writes_nothing(
    client: AsyncClient, world: World, session_factory: Factory, key: str
) -> None:
    await sign_in(client, world.author_id)

    response = await _publish(client, world.category_ids, key)

    assert response.status_code == 422
    assert await count_rows(session_factory, Post) == 0
    assert await count_rows(session_factory, OutboxEvent) == 0


@pytest.mark.parametrize("key", ["a", "A0_-" * 16])
async def test_key_at_the_length_limits_is_stored(
    client: AsyncClient, world: World, session_factory: Factory, key: str
) -> None:
    await sign_in(client, world.author_id)

    response = await _publish(client, world.category_ids, key)

    assert response.status_code == 201
    assert await _read_keys(session_factory) == [key]


async def test_repeated_key_of_a_deleted_post_is_gone(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)
    first = await _publish(client, world.category_ids, "retry-1")
    await client.delete(f"/api/posts/{first.json()['id']}")

    repeat = await _publish(client, world.category_ids, "retry-1")
    other_body = await _publish(client, world.category_ids, "retry-1", text="Other")
    new_key = await _publish(client, world.category_ids, "retry-2")

    assert (repeat.status_code, repeat.json()) == (410, {"detail": "post_deleted"})
    assert other_body.status_code == 409
    assert new_key.status_code == 201
    assert await count_rows(session_factory, Post) == 2
    events = [kind for kind, _ in await read_events(session_factory)]
    assert events == ["post_published", "post_deleted", "post_published"]

import asyncio

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import Factory, relay_all
from helpers import publish
from httpx import AsyncClient
from sqlalchemy import func, select

from feed.models.outbox import OutboxEvent
from feed.repositories import outbox, redis_keys
from feed.services.relay import relay_once


async def _stream_event_ids(app: FastAPI) -> list[str]:
    return [
        fields["event_id"] for _, fields in await app.state.redis.xrange(redis_keys.EVENT_STREAM)
    ]


async def _unpublished_count(factory: Factory) -> int:
    async with factory() as session:
        statement = select(func.count()).where(OutboxEvent.published_at.is_(None))
        return await session.scalar(statement) or 0


async def _publish_posts(client: AsyncClient, world: World, count: int) -> None:
    await sign_in(client, world.author_id)
    for _ in range(count):
        await publish(client, world.category_ids)


async def test_relay_moves_events_to_the_stream_once(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await _publish_posts(client, world, 3)

    first = await relay_all(app)
    second = await relay_all(app)

    assert (first, second) == (3, 0)
    assert len(set(await _stream_event_ids(app))) == 3
    assert await _unpublished_count(session_factory) == 0


async def test_relay_skips_events_locked_by_another_relay(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await _publish_posts(client, world, 5)

    async with session_factory() as other, other.begin():
        locked = await outbox.claim_unpublished(other, 2)
        async with asyncio.timeout(2):
            moved = await relay_once(session_factory, app.state.redis)

        assert (len(locked), moved) == (2, 3)
        assert {str(event.event_id) for event in locked}.isdisjoint(await _stream_event_ids(app))


async def test_two_parallel_relays_publish_every_event_once(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _publish_posts(client, world, 30)
    monkeypatch.setattr("feed.services.relay.RELAY_BATCH_SIZE", 7)

    await asyncio.gather(relay_all(app), relay_all(app))

    event_ids = await _stream_event_ids(app)
    assert (len(event_ids), len(set(event_ids))) == (30, 30)


async def test_relay_that_dies_before_commit_loses_nothing(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _publish_posts(client, world, 2)

    async def die(*args: object) -> None:
        raise ConnectionError("killed")

    with monkeypatch.context() as patch:
        patch.setattr(outbox, "mark_published", die)
        with pytest.raises(ConnectionError):
            await relay_once(session_factory, app.state.redis)
    assert await _unpublished_count(session_factory) == 2

    await relay_all(app)

    assert await _unpublished_count(session_factory) == 0
    assert len(set(await _stream_event_ids(app))) == 2

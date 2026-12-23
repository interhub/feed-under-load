from typing import Any

from conftest import World
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.users import User
from feed.repositories import event_stream, redis_keys
from feed.services.consumer import consume_once
from feed.services.fanout import FanoutContext
from feed.services.relay import relay_once

Factory = async_sessionmaker[AsyncSession]


def fanout_context(app: FastAPI) -> FanoutContext:
    return FanoutContext(
        app.state.redis, app.state.session_factory, app.state.settings.big_author_threshold
    )


async def relay_all(app: FastAPI) -> int:
    total = 0
    while moved := await relay_once(app.state.session_factory, app.state.redis):
        total += moved
    return total


async def consume_all(app: FastAPI, consumer_name: str = "test") -> int:
    await event_stream.ensure_group(app.state.redis)
    context = fanout_context(app)
    total = 0
    while handled := await consume_once(context, consumer_name, block_ms=None):
        total += handled
    return total


async def drain(app: FastAPI) -> None:
    await relay_all(app)
    await consume_all(app)


async def follow(client: AsyncClient, target_type: str, target_id: int) -> None:
    response = await client.post(
        "/api/follows", json={"target_type": target_type, "target_id": target_id}
    )
    assert response.status_code == 204, response.text


async def read_page(client: AsyncClient, **params: str | int) -> dict[str, Any]:
    response = await client.get("/api/feed", params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


async def feed_ids(client: AsyncClient, limit: int = 20) -> list[int]:
    """Walk every page of the signed-in user's feed."""
    body = await read_page(client, limit=limit)
    ids = [item["id"] for item in body["items"]]
    while body["next_cursor"] is not None:
        body = await read_page(client, limit=limit, cursor=body["next_cursor"])
        ids += [item["id"] for item in body["items"]]
    return ids


async def cached_ids(app: FastAPI, key: str) -> list[int]:
    return [int(member) for member in await app.state.redis.zrange(key, 0, -1, desc=True)]


async def personal_ids(app: FastAPI, world: World) -> list[int]:
    return await cached_ids(app, redis_keys.user_feed(world.reader_id))


async def set_followers_count(factory: Factory, user_id: int, count: int) -> None:
    async with factory() as session, session.begin():
        await session.execute(update(User).where(User.id == user_id).values(followers_count=count))

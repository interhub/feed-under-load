import asyncio
import time
from typing import Any

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import feed_ids, follow, read_page
from helpers import publish
from httpx import AsyncClient
from redis.asyncio import Redis
from redis.asyncio.client import Pipeline
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from test_database_down import closed_port, silent_server

from feed.cache import REQUEST_SOCKET_TIMEOUT_SECONDS, create_redis
from feed.repositories import posts
from feed.schemas.feed_position import FeedPosition
from feed.services.feed import PREPARED_READ_DEADLINE_SECONDS

SLOW_COMMAND_SECONDS = 0.4
DEADLINE_MARGIN_SECONDS = 0.4
STALLED_QUERY_SQL = "SELECT pg_sleep(5)"


class SlowPipeline(Pipeline):
    async def execute(self, raise_on_error: bool = True) -> list[Any]:
        await asyncio.sleep(SLOW_COMMAND_SECONDS)
        return await super().execute(raise_on_error)


class SlowRedis(Redis):
    """A live Redis that answers every command and pipeline after a pause."""

    async def execute_command(self, *args: Any, **options: Any) -> Any:
        await asyncio.sleep(SLOW_COMMAND_SECONDS)
        # redis-py leaves this method without annotations
        return await super().execute_command(*args, **options)  # type: ignore[no-untyped-call]

    def pipeline(self, transaction: bool = True, shard_hint: str | None = None) -> Pipeline:
        return SlowPipeline(self.connection_pool, self.response_callbacks, transaction, shard_hint)


async def _reader_with_three_posts(client: AsyncClient, world: World) -> list[int]:
    await sign_in(client, world.author_id)
    post_ids = [await publish(client, world.category_ids) for _ in range(3)]
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    return post_ids


async def _timed_first_page(client: AsyncClient) -> tuple[list[int], float]:
    started_at = time.perf_counter()
    body = await read_page(client)
    elapsed_seconds = time.perf_counter() - started_at
    return [item["id"] for item in body["items"]], elapsed_seconds


@pytest.mark.parametrize("failure", ["refused", "silent"])
async def test_feed_comes_from_the_database_when_redis_is_down(
    app: FastAPI, client: AsyncClient, world: World, failure: str
) -> None:
    await sign_in(client, world.author_id)
    post_ids = [await publish(client, world.category_ids) for _ in range(3)]
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await follow(client, "category", world.category_ids[0])

    async with silent_server() as silent_port:
        port = closed_port() if failure == "refused" else silent_port
        healthy_redis = app.state.redis
        app.state.redis = create_redis(
            f"redis://127.0.0.1:{port}/0", REQUEST_SOCKET_TIMEOUT_SECONDS
        )
        try:
            started_at = time.perf_counter()
            ids = await feed_ids(client, limit=2)
            elapsed_seconds = time.perf_counter() - started_at
        finally:
            await app.state.redis.aclose()
            app.state.redis = healthy_redis

    assert ids == post_ids[::-1]
    assert elapsed_seconds < 3


async def test_slow_redis_gives_the_database_answer_within_the_budget(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    post_ids = await _reader_with_three_posts(client, world)
    healthy_redis = app.state.redis
    app.state.redis = SlowRedis.from_url(
        app.state.settings.redis_url,
        decode_responses=True,
        protocol=2,
        socket_timeout=REQUEST_SOCKET_TIMEOUT_SECONDS,
    )
    try:
        ids, elapsed_seconds = await _timed_first_page(client)
    finally:
        await app.state.redis.aclose()
        app.state.redis = healthy_redis

    assert ids == post_ids[::-1]
    assert elapsed_seconds < PREPARED_READ_DEADLINE_SECONDS + DEADLINE_MARGIN_SECONDS


async def test_query_cut_by_the_budget_leaves_the_session_usable(
    client: AsyncClient, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    post_ids = await _reader_with_three_posts(client, world)

    async def stalled_query(
        session: AsyncSession, follower_id: int, limit: int
    ) -> list[FeedPosition]:
        await session.execute(text(STALLED_QUERY_SQL))
        return []

    with monkeypatch.context() as patch:
        patch.setattr(posts, "list_latest_of_push_followed_authors", stalled_query)
        ids, elapsed_seconds = await _timed_first_page(client)

    assert ids == post_ids[::-1]
    assert elapsed_seconds < PREPARED_READ_DEADLINE_SECONDS + DEADLINE_MARGIN_SECONDS
    assert await feed_ids(client) == post_ids[::-1]

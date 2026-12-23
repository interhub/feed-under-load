import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import Factory, follow
from helpers import publish
from httpx import AsyncClient
from sqlalchemy import text
from test_feed_outage import SlowRedis

from feed.api.feed import FEED_ANSWER_DEADLINE_SECONDS
from feed.cache import REQUEST_SOCKET_TIMEOUT_SECONDS
from feed.db import (
    REQUEST_QUERY_TIMEOUT_SECONDS,
    WORKER_QUERY_TIMEOUT_SECONDS,
    create_engine,
    create_session_factory,
)
from feed.services.feed import PREPARED_READ_DEADLINE_SECONDS

# The Next.js server gives up on the API after 1.5 s
CALLER_WAIT_SECONDS = 1.5
WHOLE_REQUEST_LIMIT_SECONDS = 1.4
# Longer than the request limit, shorter than the limit the request path had before
CUT_QUERY_SECONDS = 0.9
# Longer than any request limit, far shorter than the worker limit
WORKER_ONLY_QUERY_SECONDS = 1.2
TIMING_MARGIN_SECONDS = 0.15
SLOW_SIGN_IN_SECONDS = 0.5


async def _timed_query(factory: Factory, seconds: float) -> float:
    started_at = time.perf_counter()
    async with factory() as session:
        await session.execute(text("SELECT pg_sleep(:seconds)"), {"seconds": seconds})
    return time.perf_counter() - started_at


def test_feed_time_limits_add_up_below_the_caller_wait() -> None:
    assert PREPARED_READ_DEADLINE_SECONDS + REQUEST_QUERY_TIMEOUT_SECONDS <= (
        FEED_ANSWER_DEADLINE_SECONDS
    )
    assert FEED_ANSWER_DEADLINE_SECONDS < WHOLE_REQUEST_LIMIT_SECONDS < CALLER_WAIT_SECONDS


async def test_request_query_is_cut_at_the_request_limit(session_factory: Factory) -> None:
    started_at = time.perf_counter()
    with pytest.raises(TimeoutError):
        await _timed_query(session_factory, CUT_QUERY_SECONDS)
    elapsed_seconds = time.perf_counter() - started_at

    assert elapsed_seconds < REQUEST_QUERY_TIMEOUT_SECONDS + TIMING_MARGIN_SECONDS


async def test_worker_queries_may_run_longer_than_request_queries(
    database_url: str, session_factory: Factory
) -> None:
    worker_engine = create_engine(database_url, WORKER_QUERY_TIMEOUT_SECONDS)
    try:
        elapsed_seconds = await _timed_query(
            create_session_factory(worker_engine), WORKER_ONLY_QUERY_SECONDS
        )
    finally:
        await worker_engine.dispose()

    assert elapsed_seconds >= WORKER_ONLY_QUERY_SECONDS
    with pytest.raises(TimeoutError):
        await _timed_query(session_factory, WORKER_ONLY_QUERY_SECONDS)


@asynccontextmanager
async def _locked_table(factory: Factory, table: str) -> AsyncIterator[None]:
    """Hold a lock that makes every query touching the table wait."""
    async with factory() as session, session.begin():
        await session.execute(text(f"LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE"))
        yield


async def _hold_table_lock(
    factory: Factory, table: str, seconds: float, locked: asyncio.Event
) -> None:
    async with _locked_table(factory, table):
        locked.set()
        await asyncio.sleep(seconds)


@pytest.mark.parametrize("slow_sign_in", [False, True])
async def test_feed_answers_503_within_the_caller_wait_when_redis_and_database_are_slow(
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    slow_sign_in: bool,
) -> None:
    await sign_in(client, world.author_id)
    await publish(client, world.category_ids)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    healthy_redis = app.state.redis
    app.state.redis = SlowRedis.from_url(
        app.state.settings.redis_url,
        decode_responses=True,
        protocol=2,
        socket_timeout=REQUEST_SOCKET_TIMEOUT_SECONDS,
    )
    try:
        async with _locked_table(session_factory, "posts"):
            users_locked = asyncio.Event()
            sign_in_seconds = SLOW_SIGN_IN_SECONDS if slow_sign_in else 0
            users_lock = asyncio.create_task(
                _hold_table_lock(session_factory, "users", sign_in_seconds, users_locked)
            )
            await users_locked.wait()
            started_at = time.perf_counter()
            response = await client.get("/api/feed")
            elapsed_seconds = time.perf_counter() - started_at
            await users_lock
    finally:
        await app.state.redis.aclose()
        app.state.redis = healthy_redis

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert elapsed_seconds <= WHOLE_REQUEST_LIMIT_SECONDS

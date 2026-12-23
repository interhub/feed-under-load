import asyncio
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from conftest import World, build_client, sign_in
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from helpers import publish
from httpx import AsyncClient
from sqlalchemy import event
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import AsyncEngine
from test_database_down import silent_server

from feed.db import (
    POOL_OVERFLOW_CONNECTIONS,
    POOL_SIZE_CONNECTIONS,
    REQUEST_QUERY_TIMEOUT_SECONDS,
    create_engine,
)
from feed.request_deadline import REQUEST_DEADLINE_SECONDS, RequestDeadlineMiddleware

# Each query stays under its own limit, three of them do not fit into the request
SLOW_QUERY_SECONDS = 0.65
SLOW_HANDLER_SECONDS = REQUEST_DEADLINE_SECONDS + 0.2
ANSWER_LIMIT_SECONDS = 1.45
LARGEST_WAIT_SECONDS = 1.0
TIMING_MARGIN_SECONDS = 0.15
DEADLINE_LOGGER_NAME = "feed.request_deadline"


@contextmanager
def _slow_queries(engine: AsyncEngine) -> Iterator[None]:
    """Make the database spend SLOW_QUERY_SECONDS before every statement."""

    def delay(connection: Any, *arguments: object) -> None:
        cursor = connection.connection.cursor()
        cursor.execute(f"SELECT pg_sleep({SLOW_QUERY_SECONDS})")
        cursor.close()

    event.listen(engine.sync_engine, "before_cursor_execute", delay)
    try:
        yield
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", delay)


@pytest.mark.parametrize("request_kind", ["author_page", "publish"])
async def test_slow_database_answers_503_timeout_within_the_budget(
    app: FastAPI, client: AsyncClient, world: World, request_kind: str
) -> None:
    await sign_in(client, world.author_id)
    await publish(client, world.category_ids)
    body = {"text": "Hi", "media_url": "https://a.test/1.jpg", "category_ids": world.category_ids}

    with _slow_queries(app.state.session_factory.kw["bind"]):
        started_at = time.perf_counter()
        if request_kind == "publish":
            response = await client.post("/api/posts", json=body)
        else:
            response = await client.get("/api/posts", params={"author": "author"})
        elapsed_seconds = time.perf_counter() - started_at

    assert response.status_code == 503
    assert response.json() == {"detail": "timeout"}
    assert REQUEST_DEADLINE_SECONDS <= elapsed_seconds < ANSWER_LIMIT_SECONDS
    # The cut request leaves the pool usable
    after = await client.get("/api/posts", params={"author": "author"})
    assert after.status_code == 200
    assert len(after.json()["items"]) == 1


async def test_only_api_paths_have_the_deadline() -> None:
    application = FastAPI()
    application.add_middleware(RequestDeadlineMiddleware)

    @application.get("/health")
    @application.get("/api/anything")
    async def answer_slowly() -> None:
        await asyncio.sleep(SLOW_HANDLER_SECONDS)

    async with build_client(application) as guest:
        api, health = await asyncio.gather(guest.get("/api/anything"), guest.get("/health"))

    assert (api.status_code, api.json()) == (503, {"detail": "timeout"})
    assert health.status_code == 200


def _deadline_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == DEADLINE_LOGGER_NAME]


def _application_with_slow_and_fast_routes() -> FastAPI:
    application = FastAPI()
    application.add_middleware(RequestDeadlineMiddleware)

    @application.get("/api/feed")
    @application.get("/api/posts")
    async def answer_slowly() -> None:
        await asyncio.sleep(SLOW_HANDLER_SECONDS)

    @application.get("/api/fast")
    async def answer_at_once() -> None:
        return None

    return application


@pytest.mark.parametrize(
    ("url", "detail", "logged_request"),
    [
        ("/api/feed", "Database unavailable", "GET /api/feed"),
        ("/api/posts?author=x&cursor=abc", "timeout", "GET /api/posts"),
    ],
)
async def test_cut_request_writes_one_warning_without_the_query(
    caplog: pytest.LogCaptureFixture, url: str, detail: str, logged_request: str
) -> None:
    caplog.set_level(logging.WARNING, logger=DEADLINE_LOGGER_NAME)

    async with build_client(_application_with_slow_and_fast_routes()) as guest:
        response = await guest.get(url)

    assert (response.status_code, response.json()) == (503, {"detail": detail})
    records = _deadline_records(caplog)
    assert [(record.levelno, record.getMessage()) for record in records] == [
        (
            logging.WARNING,
            f"Request deadline {REQUEST_DEADLINE_SECONDS} s passed on {logged_request}",
        )
    ]
    logged_text = " ".join(record.getMessage() for record in records)
    assert "?" not in logged_text
    assert "cursor" not in logged_text
    assert "author" not in logged_text


async def test_fast_request_writes_no_deadline_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger=DEADLINE_LOGGER_NAME)

    async with build_client(_application_with_slow_and_fast_routes()) as guest:
        response = await guest.get("/api/fast")

    assert response.status_code == 200
    assert _deadline_records(caplog) == []


async def test_started_answer_is_not_cut_by_the_deadline(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=DEADLINE_LOGGER_NAME)
    application = FastAPI()
    application.add_middleware(RequestDeadlineMiddleware)

    async def slow_body() -> Any:
        yield "first,"
        await asyncio.sleep(SLOW_HANDLER_SECONDS)
        yield "last"

    @application.get("/api/stream")
    async def stream() -> StreamingResponse:
        return StreamingResponse(slow_body())

    async with build_client(application) as guest:
        response = await guest.get("/api/stream")

    assert (response.status_code, response.text) == (200, "first,last")
    assert _deadline_records(caplog) == []


async def test_wait_for_a_pooled_connection_is_short(database_url: str) -> None:
    engine = create_engine(database_url, REQUEST_QUERY_TIMEOUT_SECONDS)
    held = []
    try:
        for _ in range(POOL_SIZE_CONNECTIONS + POOL_OVERFLOW_CONNECTIONS):
            held.append(await engine.connect())
        started_at = time.perf_counter()
        with pytest.raises(PoolTimeoutError):
            await engine.connect()
        elapsed_seconds = time.perf_counter() - started_at
    finally:
        for connection in held:
            await connection.close()
        await engine.dispose()

    assert elapsed_seconds < LARGEST_WAIT_SECONDS + TIMING_MARGIN_SECONDS


async def test_wait_for_a_new_connection_is_short() -> None:
    async with silent_server() as port:
        engine = create_engine(
            f"postgresql+asyncpg://feed:feed@127.0.0.1:{port}/feed", REQUEST_QUERY_TIMEOUT_SECONDS
        )
        try:
            started_at = time.perf_counter()
            with pytest.raises(TimeoutError):
                await engine.connect()
            elapsed_seconds = time.perf_counter() - started_at
        finally:
            await engine.dispose()

    assert elapsed_seconds < LARGEST_WAIT_SECONDS + TIMING_MARGIN_SECONDS

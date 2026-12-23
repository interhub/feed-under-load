import asyncio
import json
import time
from collections.abc import AsyncIterator

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from helpers import publish
from httpx import AsyncClient
from test_comments_client import raw_server

from feed.clients.circuit_breaker import CircuitBreakerSettings
from feed.config import Settings

COMMENT = {"id": 1, "author_name": "Duck", "text": "Hi", "created_at": "2026-01-01T12:00:00Z"}


@pytest.fixture
def delay_seconds() -> float:
    return 0.0


@pytest.fixture
def service_calls() -> list[None]:
    return []


@pytest.fixture
async def settings(
    settings: Settings, delay_seconds: float, service_calls: list[None]
) -> AsyncIterator[Settings]:
    async def respond(writer: asyncio.StreamWriter) -> None:
        service_calls.append(None)
        await asyncio.sleep(delay_seconds)
        body = json.dumps({"items": [COMMENT]}).encode()
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            b"Content-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(body), body)
        )
        await writer.drain()

    async with raw_server(respond) as url:
        yield settings.model_copy(update={"comments_url": url})


@pytest.fixture
async def post_id(client: AsyncClient, world: World) -> int:
    await sign_in(client, world.author_id)
    published_id = await publish(client, world.category_ids)
    client.cookies.clear()
    return published_id


async def test_comments_are_cached_for_ten_seconds(
    app: FastAPI, client: AsyncClient, post_id: int
) -> None:
    shared_client = app.state.comments_client

    response = await client.get(f"/api/posts/{post_id}/comments")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "items": [COMMENT]}
    assert response.headers["cache-control"] == "public, s-maxage=10"
    assert "set-cookie" not in response.headers
    assert app.state.comments_client is shared_client


@pytest.mark.parametrize("delay_seconds", [3.0])
async def test_slow_comments_service_answers_503_in_time(client: AsyncClient, post_id: int) -> None:
    started_at = time.perf_counter()

    response = await client.get(f"/api/posts/{post_id}/comments")
    elapsed_seconds = time.perf_counter() - started_at

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert response.headers["cache-control"] == "public, s-maxage=2"
    assert elapsed_seconds < 1.1


@pytest.mark.parametrize("delay_seconds", [3.0])
async def test_open_breaker_answers_503_without_a_call(
    client: AsyncClient, post_id: int, service_calls: list[None]
) -> None:
    calls_to_open = CircuitBreakerSettings().min_calls
    await asyncio.gather(
        *(client.get(f"/api/posts/{post_id}/comments") for _ in range(calls_to_open))
    )

    response = await client.get(f"/api/posts/{post_id}/comments")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert response.headers["cache-control"] == "public, s-maxage=2"
    assert len(service_calls) == calls_to_open


async def test_unknown_post_answers_404_without_a_call(
    client: AsyncClient, post_id: int, service_calls: list[None]
) -> None:
    response = await client.get("/api/posts/100000/comments")

    assert response.status_code == 404
    assert service_calls == []


async def test_deleted_post_answers_404_without_a_call(
    client: AsyncClient, world: World, post_id: int, service_calls: list[None]
) -> None:
    await sign_in(client, world.author_id)
    assert (await client.delete(f"/api/posts/{post_id}")).status_code == 204

    response = await client.get(f"/api/posts/{post_id}/comments")

    assert response.status_code == 404
    assert service_calls == []

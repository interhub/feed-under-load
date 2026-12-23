import asyncio
import json
import time
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from test_comments_client import raw_server

from feed.config import Settings

COMMENT = {"id": 1, "author_name": "Duck", "text": "Hi", "created_at": "2026-01-01T12:00:00Z"}


@pytest.fixture
def delay_seconds() -> float:
    return 0.0


@pytest.fixture
async def settings(settings: Settings, delay_seconds: float) -> AsyncIterator[Settings]:
    async def respond(writer: asyncio.StreamWriter) -> None:
        await asyncio.sleep(delay_seconds)
        body = json.dumps({"items": [COMMENT]}).encode()
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            b"Content-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(body), body)
        )
        await writer.drain()

    async with raw_server(respond) as url:
        yield settings.model_copy(update={"comments_url": url})


async def test_comments_are_cached_for_ten_seconds(app: FastAPI, client: AsyncClient) -> None:
    shared_client = app.state.comments_client

    response = await client.get("/api/posts/7/comments")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "items": [COMMENT]}
    assert response.headers["cache-control"] == "public, s-maxage=10"
    assert "set-cookie" not in response.headers
    assert app.state.comments_client is shared_client


@pytest.mark.parametrize("delay_seconds", [3.0])
async def test_slow_comments_service_answers_unavailable_in_time(client: AsyncClient) -> None:
    started_at = time.perf_counter()

    response = await client.get("/api/posts/7/comments")
    elapsed_seconds = time.perf_counter() - started_at

    assert response.status_code == 200
    assert response.json() == {"status": "unavailable", "items": []}
    assert response.headers["cache-control"] == "public, s-maxage=2"
    assert elapsed_seconds < 1.1

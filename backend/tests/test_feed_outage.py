import time

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import feed_ids, follow
from helpers import publish
from httpx import AsyncClient
from test_database_down import closed_port, silent_server

from feed.cache import REQUEST_SOCKET_TIMEOUT_SECONDS, create_redis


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

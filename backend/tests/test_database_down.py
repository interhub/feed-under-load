import asyncio
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from httpx import AsyncClient

from feed.db import REQUEST_QUERY_TIMEOUT_SECONDS, create_engine, create_session_factory


@asynccontextmanager
async def silent_server() -> AsyncIterator[int]:
    """Accept TCP connections and never answer them."""
    release = asyncio.Event()

    async def hold(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await release.wait()
        writer.close()

    server = await asyncio.start_server(hold, "127.0.0.1", 0)
    try:
        yield server.sockets[0].getsockname()[1]
    finally:
        release.set()
        server.close()


def closed_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


@pytest.mark.parametrize("failure", ["refused", "silent", "unknown_host"])
async def test_unreachable_database_answers_503_json(
    app: FastAPI, client: AsyncClient, world: World, failure: str
) -> None:
    await sign_in(client, world.reader_id)
    async with silent_server() as silent_port:
        address = {
            "refused": f"127.0.0.1:{closed_port()}",
            "silent": f"127.0.0.1:{silent_port}",
            "unknown_host": "no-such-host.invalid:5432",
        }[failure]
        engine = create_engine(
            f"postgresql+asyncpg://feed:feed@{address}/feed", REQUEST_QUERY_TIMEOUT_SECONDS
        )
        healthy_factory = app.state.session_factory
        app.state.session_factory = create_session_factory(engine)
        try:
            read = await client.get("/api/posts/1")
            latest = await client.get("/api/posts")
            write = await client.post(
                "/api/follows", json={"target_type": "author", "target_id": world.author_id}
            )
        finally:
            app.state.session_factory = healthy_factory
            await engine.dispose()

    for response in (read, latest, write):
        assert response.status_code == 503
        assert response.json() == {"detail": "Database unavailable"}

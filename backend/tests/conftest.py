from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.redis import RedisContainer

from feed import db, request_deadline
from feed.config import Settings
from feed.main import create_app
from feed.models.base import Base
from feed.models.posts import Category
from feed.models.users import User

TEST_SESSION_SECRET = "test-only-session-secret"
BURST_TIME_LIMIT_SECONDS = 30.0


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    with PostgresContainer("postgres:17-alpine", driver="asyncpg") as postgres:
        yield postgres.get_connection_url()


@pytest.fixture(scope="session")
def redis_url() -> Iterator[str]:
    with RedisContainer("redis:7-alpine") as redis:
        yield f"redis://{redis.get_container_host_ip()}:{redis.get_exposed_port(6379)}/0"


@pytest.fixture
def patient_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """For bursts that check what is stored, not how fast one process answers them.

    Request it through usefixtures, so it applies before the app builds its engine.
    """
    monkeypatch.setattr(request_deadline, "REQUEST_DEADLINE_SECONDS", BURST_TIME_LIMIT_SECONDS)
    monkeypatch.setattr(db, "POOL_WAIT_TIMEOUT_SECONDS", BURST_TIME_LIMIT_SECONDS)


@pytest.fixture
def settings(database_url: str, redis_url: str) -> Settings:
    return Settings(
        database_url=database_url,
        redis_url=redis_url,
        session_secret=SecretStr(TEST_SESSION_SECRET),
    )


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    application = create_app(settings)
    async with application.router.lifespan_context(application):
        tables = ", ".join(Base.metadata.tables)
        async with application.state.session_factory() as session, session.begin():
            await session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
        await application.state.redis.flushdb()
        yield application


@pytest.fixture
def session_factory(app: FastAPI) -> async_sessionmaker[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = app.state.session_factory
    return factory


def build_client(app: FastAPI) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with build_client(app) as guest:
        yield guest


@dataclass(frozen=True)
class World:
    """Two users and two categories every flow test starts from."""

    reader_id: int
    author_id: int
    category_ids: list[int]


@pytest.fixture
async def world(session_factory: async_sessionmaker[AsyncSession]) -> World:
    reader = User(handle="reader", name="Reader", bio="Reads", avatar_url="https://a.test/r")
    author = User(handle="author", name="Author", bio="Writes", avatar_url="https://a.test/a")
    categories = [Category(slug="nature", title="Nature"), Category(slug="food", title="Food")]
    async with session_factory() as session, session.begin():
        session.add_all([reader, author, *categories])
    return World(reader.id, author.id, [category.id for category in categories])


async def sign_in(client: AsyncClient, user_id: int) -> None:
    response = await client.post("/api/session", json={"user_id": user_id})
    assert response.status_code == 204

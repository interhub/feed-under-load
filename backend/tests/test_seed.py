import asyncio

from fastapi import FastAPI
from helpers import count_rows
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.config import Settings
from feed.main import create_app
from feed.models.posts import Category, Post
from feed.models.users import User
from feed.seed import seed_demo_data


async def test_seed_on_startup_runs_once(
    settings: Settings, app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    seeded = create_app(settings.model_copy(update={"seed_demo": True}))
    async with seeded.router.lifespan_context(seeded):
        await asyncio.gather(*(seed_demo_data(session_factory) for _ in range(3)))

    async with session_factory() as session:
        big_authors = list(await session.scalars(select(User).where(User.followers_count > 10_000)))
    assert await count_rows(session_factory, User) == 9
    assert await count_rows(session_factory, Category) == 4
    assert await count_rows(session_factory, Post) == 40
    assert len(big_authors) == 1


async def test_seed_is_off_by_default(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    assert await count_rows(session_factory, User) == 0

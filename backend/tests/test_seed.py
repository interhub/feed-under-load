import asyncio
from datetime import timedelta
from itertools import pairwise

from conftest import build_client, sign_in
from fastapi import FastAPI
from feed_helpers import relay_all
from helpers import count_rows, read_events
from httpx import AsyncClient
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.config import Settings
from feed.main import create_app
from feed.models.follows import AuthorFollow, CategoryFollow
from feed.models.outbox import OutboxEvent
from feed.models.posts import Category, Post
from feed.models.users import User
from feed.seed import BIG_AUTHOR_HANDLE, seed_demo_data


async def test_seed_on_startup_runs_once(
    settings: Settings, app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    seeded = create_app(settings.model_copy(update={"seed_demo": True}))
    async with seeded.router.lifespan_context(seeded):
        await asyncio.gather(*(seed_demo_data(session_factory) for _ in range(3)))

    async with session_factory() as session:
        big_authors = list(await session.scalars(select(User).where(User.followers_count > 10_000)))
        pull_mode_handles = list(
            await session.scalars(select(User.handle).where(User.pull_mode.is_(True)))
        )
    assert await count_rows(session_factory, User) == 9
    assert await count_rows(session_factory, Category) == 5
    assert await count_rows(session_factory, Post) == 40
    assert len(big_authors) == 1
    assert pull_mode_handles == [BIG_AUTHOR_HANDLE]


async def test_seed_is_off_by_default(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    assert await count_rows(session_factory, User) == 0


async def test_seed_posts_have_own_photos_and_two_line_texts(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await seed_demo_data(session_factory)

    async with session_factory() as session:
        newest_first = list(
            await session.execute(
                select(User.handle, Post.media_url, Post.text, Post.created_at)
                .join(User, User.id == Post.author_id)
                .order_by(Post.created_at.desc())
            )
        )
    media_urls = [media_url for _, media_url, _, _ in newest_first]
    assert len({url.rsplit("-", 1)[0] for url in media_urls}) == 40
    assert newest_first[0][0] == "night_city"
    assert media_urls[0] == "/photos/rain-street-1600.webp"
    assert all(url.endswith("-1600.webp") for url in media_urls[:12])
    assert all(url.endswith("-960.webp") for url in media_urls[12:])
    assert all(len(text.split("\n")) == 2 for _, _, text, _ in newest_first)
    dates = [created_at for _, _, _, created_at in newest_first]
    assert {newer - older for newer, older in pairwise(dates)} == {timedelta(minutes=37)}
    assert newest_first[-1][2] == (
        "Вечерний аэропорт: все летят, и никто не спешит.\n"
        "Табло обновляется, кофе остывает, до посадки полтора часа."
    )


async def test_profile_returns_the_cover_of_an_author_and_null_without_one(
    app: FastAPI, client: AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await seed_demo_data(session_factory)

    author = (await client.get("/api/users/night_city")).json()
    reader = (await client.get("/api/users/anna")).json()

    assert author["avatar_url"] == "/photos/avatar-night-city-320.webp"
    assert author["cover_url"] == "/photos/cover-night-city-1600.webp"
    assert reader["avatar_url"] == ""
    assert reader["cover_url"] is None


async def _read_follows(
    factory: async_sessionmaker[AsyncSession],
) -> dict[str, tuple[list[str], list[str]]]:
    """Followed author handles and category slugs of each follower."""
    found: dict[str, tuple[list[str], list[str]]] = {}
    async with factory() as session:
        authors = await session.execute(
            select(AuthorFollow.follower_id, User.handle)
            .join(User, User.id == AuthorFollow.author_id)
            .order_by(User.handle)
        )
        categories = await session.execute(
            select(CategoryFollow.follower_id, Category.slug).join(
                Category, Category.id == CategoryFollow.category_id
            )
        )
        handle_rows = await session.execute(select(User.id, User.handle))
        handles = {user_id: handle for user_id, handle in handle_rows}
    for follower_id, handle in authors:
        found.setdefault(handles[follower_id], ([], []))[0].append(handle)
    for follower_id, slug in categories:
        found.setdefault(handles[follower_id], ([], []))[1].append(slug)
    return found


EXPECTED_FOLLOWS = {
    "anna": (["far_light", "hot_kitchen", "night_city"], ["travel"]),
    "boris": (["in_motion", "night_city", "rehearsal"], ["city"]),
    "vera": (["facade", "far_light", "night_city", "rehearsal"], ["stage"]),
}


async def _read_followers_counts(factory: async_sessionmaker[AsyncSession]) -> dict[str, int]:
    async with factory() as session:
        rows = await session.execute(select(User.handle, User.followers_count))
        return {handle: count for handle, count in rows}


async def _follow_event_count(factory: async_sessionmaker[AsyncSession]) -> int:
    return [name for name, _ in await read_events(factory)].count("followed")


async def test_seed_follows_authors_and_a_category_through_the_service(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await seed_demo_data(session_factory)
    await relay_all(app)

    counts = await _read_followers_counts(session_factory)
    assert await _read_follows(session_factory) == EXPECTED_FOLLOWS
    assert counts["night_city"] == 15_003
    assert counts["rehearsal"] == 2
    assert counts["hot_kitchen"] == 1
    assert await _follow_event_count(session_factory) == 13
    async with build_client(app) as demo:
        await sign_in(demo, 1)
        assert (await demo.get("/api/feed")).json()["items"]


async def test_seeded_database_without_follows_gets_them(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await seed_demo_data(session_factory)
    async with session_factory() as session, session.begin():
        await session.execute(delete(AuthorFollow))
        await session.execute(delete(CategoryFollow))
        await session.execute(delete(OutboxEvent))
        await session.execute(update(User).values(followers_count=0))

    await seed_demo_data(session_factory)

    assert await _read_follows(session_factory) == EXPECTED_FOLLOWS
    assert await _follow_event_count(session_factory) == 13
    assert await count_rows(session_factory, Post) == 40


async def test_database_with_other_demo_authors_starts_without_changes(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    async with session_factory() as session, session.begin():
        session.add(User(handle="anna", name="Анна", bio="", avatar_url=""))
        session.add(User(handle="old_author", name="Старый автор", bio="", avatar_url=""))

    await seed_demo_data(session_factory)

    assert await count_rows(session_factory, User) == 2
    assert await count_rows(session_factory, Post) == 0
    assert await count_rows(session_factory, AuthorFollow) == 0


async def test_rerun_and_parallel_runs_add_no_follows(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await asyncio.gather(*(seed_demo_data(session_factory) for _ in range(3)))
    await relay_all(app)
    counts = await _read_followers_counts(session_factory)

    await seed_demo_data(session_factory)
    await relay_all(app)

    assert await _read_followers_counts(session_factory) == counts
    assert counts["night_city"] == 15_003
    assert await count_rows(session_factory, AuthorFollow) == 10
    assert await count_rows(session_factory, CategoryFollow) == 3
    assert await _follow_event_count(session_factory) == 13

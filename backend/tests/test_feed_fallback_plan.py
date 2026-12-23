"""The PostgreSQL reads of a feed use the indexes of the followed sources."""

import json
from collections.abc import Awaitable, Callable, Iterator, Sized
from typing import Any

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import Factory, read_page
from httpx import AsyncClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession

from feed.db import create_engine, create_session_factory
from feed.repositories import feed_cache, posts
from feed.repositories.posts import FeedSources
from feed.schemas.feed_position import FeedPosition

BUSY_POSTS_COUNT = 20_000
RARE_POSTS_COUNT = 3
PAGE_LIMIT = 21
# Far above the request limit: bulk inserts are slow on a loaded machine
CROWD_INSERT_TIMEOUT_SECONDS = 60.0
# A scan of these reads one source or one post; the recency index alone reads every post
SOURCE_INDEXES = {"ix_posts_author_id_created_at_id", "pk_posts"}
# A busy author nobody follows, with a post a minute and half of them in the second category,
# and a rare author with a post a day, all of them in the first category
CROWD_SQL = (
    "INSERT INTO users (handle, name, bio, avatar_url) VALUES"
    " ('busy', 'Busy', 'Bio', 'https://a.test/b'), ('rare', 'Rare', 'Bio', 'https://a.test/r')",
    "INSERT INTO posts (author_id, text, media_url, created_at)"
    " SELECT (SELECT id FROM users WHERE handle = 'busy'), 'Bulk', 'https://a.test/b.jpg',"
    " now() - n * interval '1 minute' FROM generate_series(1, :busy_rows) n",
    "INSERT INTO posts (author_id, text, media_url, created_at)"
    " SELECT (SELECT id FROM users WHERE handle = 'rare'), 'Rare', 'https://a.test/r.jpg',"
    " now() - n * interval '1 day' FROM generate_series(1, :rare_rows) n",
    # A trigger looks up each post; stale statistics would make that a sequential scan
    "ANALYZE posts",
    "INSERT INTO post_categories (post_id, category_id)"
    " SELECT id, :second_category_id FROM posts WHERE text = 'Bulk' AND id % 2 = 0",
    "INSERT INTO post_categories (post_id, category_id)"
    " SELECT id, :first_category_id FROM posts WHERE text = 'Rare'",
    "ANALYZE users, posts, post_categories, author_follows, category_follows",
)
FOLLOW_RARE_SQL = (
    "INSERT INTO author_follows (follower_id, author_id)"
    " SELECT :reader_id, id FROM users WHERE handle = 'rare'",
    "INSERT INTO category_follows (follower_id, category_id)"
    " VALUES (:reader_id, :first_category_id)",
    "ANALYZE author_follows, category_follows",
)
NEWEST_RARE_SQL = (
    "SELECT created_at, id FROM posts WHERE text = 'Rare' ORDER BY created_at DESC LIMIT 1"
)


async def _run_slow_sql(database_url: str, statements: tuple[str, ...], world: World) -> None:
    engine = create_engine(database_url, CROWD_INSERT_TIMEOUT_SECONDS)
    parameters = {
        "busy_rows": BUSY_POSTS_COUNT,
        "rare_rows": RARE_POSTS_COUNT,
        "reader_id": world.reader_id,
        "first_category_id": world.category_ids[0],
        "second_category_id": world.category_ids[1],
    }
    try:
        async with create_session_factory(engine)() as session, session.begin():
            for statement in statements:
                await session.execute(text(statement), parameters)
    finally:
        await engine.dispose()


def _plan_nodes(node: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield node
    for child in node.get("Plans", []):
        yield from _plan_nodes(child)


FeedQuery = Callable[[AsyncSession], Awaitable[Sized]]


async def _scans_of_posts(factory: Factory, query: FeedQuery) -> tuple[int, list[tuple[str, str]]]:
    """Run the query and explain every statement it sent."""
    captured: list[tuple[str, Any]] = []

    def capture(
        connection: Any, cursor: Any, statement: str, parameters: Any, context: Any, many: bool
    ) -> None:
        captured.append((statement, parameters))

    async with factory() as session:
        connection = await session.connection()
        sync_engine = connection.sync_engine
        event.listen(sync_engine, "before_cursor_execute", capture)
        try:
            found = await query(session)
        finally:
            event.remove(sync_engine, "before_cursor_execute", capture)
        scans: list[tuple[str, str]] = []
        for statement, statement_parameters in captured:
            explained = await connection.exec_driver_sql(
                f"EXPLAIN (FORMAT JSON) {statement}", statement_parameters
            )
            reply = explained.scalar_one()
            plan = json.loads(reply) if isinstance(reply, str) else reply
            scans += [
                (node["Node Type"], node.get("Index Name", ""))
                for node in _plan_nodes(plan[0]["Plan"])
                if node.get("Relation Name") == "posts"
            ]
    return len(found), scans


async def _scans_of_posts_in_feed_read(
    factory: Factory, world: World, sources: FeedSources, before: FeedPosition | None
) -> tuple[int, list[tuple[str, str]]]:
    """Read the feed from PostgreSQL and explain every statement the read sent."""

    async def read(session: AsyncSession) -> Sized:
        return await posts.list_feed(session, world.reader_id, sources, PAGE_LIMIT, before=before)

    return await _scans_of_posts(factory, read)


def _assert_reads_only_source_indexes(scans: list[tuple[str, str]]) -> None:
    assert scans
    assert all(node_type != "Seq Scan" for node_type, _ in scans), scans
    assert all(index_name in SOURCE_INDEXES for _, index_name in scans), scans


async def test_reader_without_follows_gets_an_empty_feed_from_source_indexes(
    app: FastAPI, client: AsyncClient, world: World, database_url: str, session_factory: Factory
) -> None:
    await _run_slow_sql(database_url, CROWD_SQL, world)
    await sign_in(client, world.reader_id)

    body = await read_page(client)
    found, scans = await _scans_of_posts_in_feed_read(
        session_factory, world, FeedSources([], []), None
    )

    assert body == {"items": [], "next_cursor": None}
    assert found == 0
    _assert_reads_only_source_indexes(scans)


@pytest.mark.parametrize("with_cursor", [False, True])
async def test_reader_of_rare_sources_reads_them_from_source_indexes(
    app: FastAPI, world: World, database_url: str, session_factory: Factory, with_cursor: bool
) -> None:
    await _run_slow_sql(database_url, CROWD_SQL + FOLLOW_RARE_SQL, world)
    async with session_factory() as session:
        newest_rare_at, newest_rare_id = (await session.execute(text(NEWEST_RARE_SQL))).one()
    before = FeedPosition.of(newest_rare_at, newest_rare_id) if with_cursor else None
    sources = FeedSources([], [world.category_ids[0]])

    found, scans = await _scans_of_posts_in_feed_read(session_factory, world, sources, before)

    assert found == RARE_POSTS_COUNT - int(with_cursor)
    _assert_reads_only_source_indexes(scans)


async def test_rebuild_for_a_reader_of_one_rare_author_reads_its_index(
    app: FastAPI, world: World, database_url: str, session_factory: Factory
) -> None:
    await _run_slow_sql(database_url, CROWD_SQL + FOLLOW_RARE_SQL, world)

    async def rebuild(session: AsyncSession) -> Sized:
        return await posts.list_latest_of_push_followed_authors(
            session, world.reader_id, feed_cache.FEED_MAX_ENTRIES
        )

    found, scans = await _scans_of_posts(session_factory, rebuild)

    assert found == RARE_POSTS_COUNT
    _assert_reads_only_source_indexes(scans)

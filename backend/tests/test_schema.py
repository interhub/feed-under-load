from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import FastAPI
from sqlalchemy import Connection, event, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.db import create_engine, create_session_factory
from feed.models.base import Base
from feed.repositories import follows, posts

AUTHOR_ID = 1
CATEGORY_ID = 1
BATCH_SIZE = 1000
CROWD_ROWS = 20_000
# Far above the request limit: bulk inserts are slow on a loaded machine
CROWD_INSERT_TIMEOUT_SECONDS = 60.0
# One author with a post per minute, all in one category and followed by everyone
CROWD_SQL = (
    "INSERT INTO users (handle, name, bio, avatar_url)"
    " SELECT 'crowd' || n, 'Crowd', 'Bio', 'https://a.test/c' FROM generate_series(1, :rows) n",
    "INSERT INTO categories (slug, title) VALUES ('crowd', 'Crowd')",
    "INSERT INTO posts (author_id, text, media_url, created_at)"
    " SELECT :author_id, 'Bulk', 'https://a.test/b.jpg', now() - n * interval '1 minute'"
    " FROM generate_series(1, :rows) n",
    # A trigger looks up each post; stale statistics would make that a sequential scan
    "ANALYZE posts",
    "INSERT INTO post_categories (post_id, category_id) SELECT id, :category_id FROM posts",
    "INSERT INTO author_follows (follower_id, author_id)"
    " SELECT id, :author_id FROM users WHERE id <> :author_id",
    "ANALYZE users, posts, post_categories, author_follows",
)


async def test_migration_creates_tables_matching_the_models(
    app: FastAPI, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    def read_schema(connection: Connection) -> tuple[set[str], list[object], list[str]]:
        inspector = inspect(connection)
        difference = compare_metadata(MigrationContext.configure(connection), Base.metadata)
        follow_keys = [
            ",".join(inspector.get_pk_constraint(table)["constrained_columns"])
            for table in ("author_follows", "category_follows")
        ]
        return set(inspector.get_table_names()), list(difference), follow_keys

    async with session_factory() as session:
        connection = await session.connection()
        tables, difference, follow_keys = await connection.run_sync(read_schema)

    assert tables >= {
        "users",
        "categories",
        "posts",
        "post_categories",
        "author_follows",
        "category_follows",
        "outbox",
    }
    assert difference == []
    assert follow_keys == ["follower_id,author_id", "follower_id,category_id"]


async def _read_latest_of_category(session: AsyncSession) -> object:
    return await posts.list_latest_of_category(session, CATEGORY_ID, BATCH_SIZE)


async def _read_follower_batch(session: AsyncSession) -> object:
    return await follows.list_follower_ids(session, AUTHOR_ID, 0, BATCH_SIZE)


async def _insert_crowd(database_url: str) -> None:
    engine = create_engine(database_url, CROWD_INSERT_TIMEOUT_SECONDS)
    parameters = {"rows": CROWD_ROWS, "author_id": AUTHOR_ID, "category_id": CATEGORY_ID}
    try:
        async with create_session_factory(engine)() as session, session.begin():
            for statement in CROWD_SQL:
                await session.execute(text(statement), parameters)
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    ("read", "index_name"),
    [
        (_read_latest_of_category, "ix_post_categories_category_id_post_created_at_post_id"),
        (_read_follower_batch, "ix_author_follows_author_id_follower_id"),
    ],
)
async def test_fallback_queries_read_rows_in_index_order(
    app: FastAPI,
    database_url: str,
    session_factory: async_sessionmaker[AsyncSession],
    read: Callable[[AsyncSession], Awaitable[object]],
    index_name: str,
) -> None:
    await _insert_crowd(database_url)
    captured: list[tuple[str, Any]] = []

    def capture(
        connection: Any, cursor: Any, statement: str, parameters: Any, context: Any, many: bool
    ) -> None:
        captured.append((statement, parameters))

    async with session_factory() as session:
        # Leave only plain index scans, with or without a sort after them
        await session.execute(text("SET LOCAL enable_seqscan = off"))
        await session.execute(text("SET LOCAL enable_bitmapscan = off"))
        connection = await session.connection()
        sync_engine = connection.sync_engine
        event.listen(sync_engine, "before_cursor_execute", capture)
        try:
            await read(session)
        finally:
            event.remove(sync_engine, "before_cursor_execute", capture)
        [(statement, statement_parameters)] = captured
        explained = await connection.exec_driver_sql(f"EXPLAIN {statement}", statement_parameters)
        plan = "\n".join(row[0] for row in explained)

    assert index_name in plan
    assert "Sort" not in plan

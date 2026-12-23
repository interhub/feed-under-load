from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import FastAPI
from sqlalchemy import Connection, inspect
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.base import Base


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

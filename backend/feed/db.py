from pathlib import Path

from alembic.config import Config
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from alembic import command

# Below the request deadline, like the wait for a pooled connection
CONNECT_TIMEOUT_SECONDS = 1.0
# A feed read gives Redis 0.6 s and its PostgreSQL fallback this much, inside the 1.3 s
# answer deadline of every API request; the Next.js server that calls the API waits 1.5 s
REQUEST_QUERY_TIMEOUT_SECONDS = 0.7
# The relay and the fan-out have no caller waiting on them
WORKER_QUERY_TIMEOUT_SECONDS = 5.0
POOL_WAIT_TIMEOUT_SECONDS = 1.0
POOL_SIZE_CONNECTIONS = 10
POOL_OVERFLOW_CONNECTIONS = 10
ALEMBIC_CONFIG_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def create_engine(database_url: str, query_timeout_seconds: float) -> AsyncEngine:
    return create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=POOL_SIZE_CONNECTIONS,
        max_overflow=POOL_OVERFLOW_CONNECTIONS,
        pool_timeout=POOL_WAIT_TIMEOUT_SECONDS,
        connect_args={"timeout": CONNECT_TIMEOUT_SECONDS, "command_timeout": query_timeout_seconds},
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


def upgrade_schema(database_url: str) -> None:
    """Apply all migrations; blocking, call it from a worker thread."""
    config = Config(ALEMBIC_CONFIG_PATH)
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")

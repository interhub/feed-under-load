from pathlib import Path

from alembic.config import Config
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from alembic import command

CONNECT_TIMEOUT_SECONDS = 2.0
QUERY_TIMEOUT_SECONDS = 5.0
POOL_WAIT_TIMEOUT_SECONDS = 3.0
POOL_SIZE_CONNECTIONS = 10
POOL_OVERFLOW_CONNECTIONS = 10
ALEMBIC_CONFIG_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=POOL_SIZE_CONNECTIONS,
        max_overflow=POOL_OVERFLOW_CONNECTIONS,
        pool_timeout=POOL_WAIT_TIMEOUT_SECONDS,
        connect_args={"timeout": CONNECT_TIMEOUT_SECONDS, "command_timeout": QUERY_TIMEOUT_SECONDS},
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


def upgrade_schema(database_url: str) -> None:
    """Apply all migrations; blocking, call it from a worker thread."""
    config = Config(ALEMBIC_CONFIG_PATH)
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")

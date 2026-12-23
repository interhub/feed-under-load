"""Background process: the outbox relay and the fan-out consumer."""

import asyncio
import logging
import signal
import socket
from collections.abc import Awaitable, Callable

from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from feed.cache import WORKER_SOCKET_TIMEOUT_SECONDS, create_redis
from feed.config import Settings, get_settings
from feed.db import WORKER_QUERY_TIMEOUT_SECONDS, create_engine, create_session_factory
from feed.services.consumer import consume_once
from feed.services.fanout import FanoutContext
from feed.services.relay import relay_once

RELAY_IDLE_SECONDS = 0.5
ERROR_PAUSE_SECONDS = 1.0

logger = logging.getLogger(__name__)


async def repeat(step: Callable[[], Awaitable[int]], idle_seconds: float) -> None:
    """Run a step forever; a lost database or Redis is waited out."""
    while True:
        try:
            handled_count = await step()
        except (RedisError, SQLAlchemyError, OSError) as error:
            logger.error("worker step failed: %r", error)
            await asyncio.sleep(ERROR_PAUSE_SECONDS)
            continue
        if handled_count == 0:
            await asyncio.sleep(idle_seconds)


async def run(settings: Settings) -> None:
    engine = create_engine(settings.database_url, WORKER_QUERY_TIMEOUT_SECONDS)
    redis = create_redis(settings.redis_url, WORKER_SOCKET_TIMEOUT_SECONDS)
    session_factory = create_session_factory(engine)
    context = FanoutContext(redis, session_factory)
    consumer_name = socket.gethostname()
    main_task = asyncio.current_task()
    assert main_task is not None
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, main_task.cancel)
    try:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(
                repeat(
                    lambda: relay_once(session_factory, redis, settings.big_author_threshold),
                    RELAY_IDLE_SECONDS,
                )
            )
            # The blocking read of the stream is the pause of the consumer
            tasks.create_task(repeat(lambda: consume_once(context, consumer_name), 0))
    finally:
        await redis.aclose()
        await engine.dispose()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run(get_settings()))
    except asyncio.CancelledError:
        logger.info("worker stopped")


if __name__ == "__main__":
    main()

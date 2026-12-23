"""The Redis Stream of domain events and the memory of processed ones."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, cast

from redis.asyncio import Redis
from redis.exceptions import ResponseError

from feed.repositories import redis_keys

STREAM_MAX_ENTRIES = 1_000_000
DEAD_STREAM_MAX_ENTRIES = 1000
PROCESSED_EVENTS_TTL_SECONDS = 7 * 24 * 60 * 60
STREAM_START_ID = "0-0"

# The stubs of redis-py do not accept a plain dict of strings
StreamFields = dict[Any, Any]
# Reply of XREADGROUP in protocol 2: streams with their entries
ReadReply = list[tuple[str, list[tuple[str, dict[str, str]]]]]


@dataclass(frozen=True)
class StreamEntry:
    entry_id: str
    fields: dict[str, str]


async def append(redis: Redis, messages: Sequence[dict[str, str]]) -> None:
    async with redis.pipeline(transaction=False) as pipeline:
        for message in messages:
            pipeline.xadd(
                redis_keys.EVENT_STREAM,
                cast(StreamFields, message),
                maxlen=STREAM_MAX_ENTRIES,
                approximate=True,
            )
        await pipeline.execute()


async def ensure_group(redis: Redis) -> None:
    try:
        await redis.xgroup_create(
            redis_keys.EVENT_STREAM, redis_keys.CONSUMER_GROUP, id="0", mkstream=True
        )
    except ResponseError as error:
        if not str(error).startswith("BUSYGROUP"):
            raise


async def claim_stale(
    redis: Redis, consumer_name: str, min_idle_ms: int, count: int
) -> list[StreamEntry]:
    """Take over entries that were delivered long ago and never acknowledged."""
    reply = await redis.xautoclaim(
        redis_keys.EVENT_STREAM,
        redis_keys.CONSUMER_GROUP,
        consumer_name,
        min_idle_time=min_idle_ms,
        start_id=STREAM_START_ID,
        count=count,
    )
    return [StreamEntry(entry_id, fields) for entry_id, fields in reply[1]]


async def read_new(
    redis: Redis, consumer_name: str, count: int, block_ms: int | None
) -> list[StreamEntry]:
    reply = await redis.xreadgroup(
        redis_keys.CONSUMER_GROUP,
        consumer_name,
        {redis_keys.EVENT_STREAM: ">"},
        count=count,
        block=block_ms,
    )
    return [
        StreamEntry(entry_id, fields)
        for _, stream_entries in cast(ReadReply, reply or [])
        for entry_id, fields in stream_entries
    ]


async def is_processed(redis: Redis, day: date, event_id: str) -> bool:
    return bool(await redis.sismember(redis_keys.processed_events(day), event_id))


async def acknowledge(redis: Redis, entry_id: str, day: date, event_id: str) -> None:
    """Remember the event and release its entry in one step."""
    async with redis.pipeline(transaction=True) as pipeline:
        # Intentional: the day's set has no size cap, a dropped id would let its event run twice.
        # The key lifetime bounds it: about 432 000 ids a day at 5 posts a second
        pipeline.sadd(redis_keys.processed_events(day), event_id)
        pipeline.expire(redis_keys.processed_events(day), PROCESSED_EVENTS_TTL_SECONDS)
        pipeline.xack(redis_keys.EVENT_STREAM, redis_keys.CONSUMER_GROUP, entry_id)
        await pipeline.execute()


async def reject(redis: Redis, entry: StreamEntry) -> None:
    """Move an unreadable entry aside so that it is not delivered again."""
    async with redis.pipeline(transaction=True) as pipeline:
        pipeline.xadd(
            redis_keys.DEAD_EVENT_STREAM,
            cast(StreamFields, entry.fields),
            maxlen=DEAD_STREAM_MAX_ENTRIES,
        )
        pipeline.xack(redis_keys.EVENT_STREAM, redis_keys.CONSUMER_GROUP, entry.entry_id)
        await pipeline.execute()

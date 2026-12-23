"""Delivery of stream events to the fan-out, at least once."""

import logging

from pydantic import ValidationError
from redis.exceptions import RedisError, ResponseError
from sqlalchemy.exc import SQLAlchemyError

from feed.models.outbox import EventType
from feed.repositories import event_stream
from feed.repositories.event_stream import StreamEntry
from feed.schemas.events import (
    FollowPayload,
    PostDeletedPayload,
    PostPublishedPayload,
    StreamEvent,
)
from feed.services import fanout
from feed.services.fanout import FanoutContext

READ_BATCH_SIZE = 50
CLAIM_IDLE_MS = 30_000
BLOCK_MS = 1000

logger = logging.getLogger(__name__)


async def consume_once(
    context: FanoutContext,
    consumer_name: str,
    claim_idle_ms: int = CLAIM_IDLE_MS,
    block_ms: int | None = BLOCK_MS,
) -> int:
    """Handle one batch: abandoned entries first, then new ones. Return its size."""
    try:
        entries = await event_stream.claim_stale(
            context.redis, consumer_name, claim_idle_ms, READ_BATCH_SIZE
        ) or await event_stream.read_new(context.redis, consumer_name, READ_BATCH_SIZE, block_ms)
    except ResponseError as error:
        if not str(error).startswith("NOGROUP"):
            raise
        await event_stream.ensure_group(context.redis)
        return 0
    for entry in entries:
        await _handle(context, entry)
    return len(entries)


async def _handle(context: FanoutContext, entry: StreamEntry) -> None:
    """Acknowledge only after success; a failed entry stays pending and comes back."""
    try:
        event = StreamEvent.model_validate(entry.fields)
        day = event.created_at.date()
        event_id = str(event.event_id)
        if not await event_stream.is_processed(context.redis, day, event_id):
            await _apply(context, event)
        await event_stream.acknowledge(context.redis, entry.entry_id, day, event_id)
    except ValidationError as error:
        logger.error("unreadable event entry_id=%s error=%s", entry.entry_id, error)
        await event_stream.reject(context.redis, entry)
    except (RedisError, SQLAlchemyError, OSError) as error:
        logger.warning("event left pending entry_id=%s error=%r", entry.entry_id, error)


async def _apply(context: FanoutContext, event: StreamEvent) -> None:
    match event.type:
        case EventType.POST_PUBLISHED:
            await fanout.spread_post(
                context, PostPublishedPayload.model_validate_json(event.payload)
            )
        case EventType.POST_DELETED:
            await fanout.withdraw_post(
                context, PostDeletedPayload.model_validate_json(event.payload)
            )
        case EventType.FOLLOWED:
            await fanout.backfill_follow(context, FollowPayload.model_validate_json(event.payload))
        case EventType.UNFOLLOWED:
            await fanout.forget_unfollowed(
                context, FollowPayload.model_validate_json(event.payload)
            )

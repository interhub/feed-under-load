"""Moving committed outbox events into the stream."""

import json

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.repositories import event_stream, outbox

RELAY_BATCH_SIZE = 100


async def relay_once(session_factory: async_sessionmaker[AsyncSession], redis: Redis) -> int:
    """Publish one batch and return its size.

    A crash before the commit publishes the batch again; the consumer skips repeats.
    """
    async with session_factory() as session, session.begin():
        events = await outbox.claim_unpublished(session, RELAY_BATCH_SIZE)
        if not events:
            return 0
        await event_stream.append(
            redis,
            [
                {
                    "event_id": str(event.event_id),
                    "type": event.type,
                    "payload": json.dumps(event.payload),
                    "created_at": event.created_at.isoformat(),
                }
                for event in events
            ],
        )
        await outbox.mark_published(session, [event.id for event in events])
    return len(events)

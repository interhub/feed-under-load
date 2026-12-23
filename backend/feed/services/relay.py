"""Moving committed outbox events into the stream."""

import json

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.repositories import event_stream, outbox, users
from feed.services.audience import sum_followers_changes

RELAY_BATCH_SIZE = 100


async def relay_once(
    session_factory: async_sessionmaker[AsyncSession], redis: Redis, big_author_threshold: int
) -> int:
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
        # Intentional: followers_count and pull_mode trail the follows. A count in the follow
        # request would hold the author's row until that commit, and parallel follows of one
        # author would queue past the request query limit. Here a batch changes each author
        # once, last before the commit that marks its events published, so a follow is counted
        # exactly once. The lag is the relay pause (RELAY_IDLE_SECONDS, 0.5 s) plus the outbox
        # backlog in front of the event; while the worker is down the count waits, nothing is lost.
        changes = sum_followers_changes(events)
        await users.add_followers(session, changes, big_author_threshold)
    return len(events)

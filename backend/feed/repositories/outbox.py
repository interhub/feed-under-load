from collections.abc import Sequence

from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.outbox import EventType, OutboxEvent


def add_event(session: AsyncSession, event_type: EventType, payload: BaseModel) -> None:
    """Queue an event inside the current transaction of the session."""
    session.add(OutboxEvent(type=event_type, payload=payload.model_dump(mode="json")))


async def claim_unpublished(session: AsyncSession, limit: int) -> Sequence[OutboxEvent]:
    """Lock the oldest unpublished events that no other relay holds."""
    statement = (
        select(OutboxEvent)
        .where(OutboxEvent.published_at.is_(None))
        .order_by(OutboxEvent.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    return (await session.scalars(statement)).all()


async def mark_published(session: AsyncSession, event_ids: list[int]) -> None:
    await session.execute(
        update(OutboxEvent).where(OutboxEvent.id.in_(event_ids)).values(published_at=func.now())
    )

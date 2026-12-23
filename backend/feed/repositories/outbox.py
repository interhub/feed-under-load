from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.outbox import EventType, OutboxEvent


def add_event(session: AsyncSession, event_type: EventType, payload: BaseModel) -> None:
    """Queue an event inside the current transaction of the session."""
    session.add(OutboxEvent(type=event_type, payload=payload.model_dump(mode="json")))

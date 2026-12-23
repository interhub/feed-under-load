"""Payloads of the outbox events."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from feed.models.outbox import EventType
from feed.schemas.follows import TargetType


class StreamEvent(BaseModel):
    """One entry of the event stream; `payload` is JSON of the model of its type."""

    event_id: UUID
    type: EventType
    payload: str
    created_at: datetime


class PostPublishedPayload(BaseModel):
    post_id: int
    author_id: int
    category_ids: list[int]
    created_at: datetime


class PostDeletedPayload(BaseModel):
    post_id: int
    author_id: int
    category_ids: list[int]


class FollowPayload(BaseModel):
    follower_id: int
    target_type: TargetType
    target_id: int

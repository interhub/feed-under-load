"""Payloads of the outbox events."""

from datetime import datetime

from pydantic import BaseModel

from feed.schemas.follows import TargetType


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

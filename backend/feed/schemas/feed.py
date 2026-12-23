from pydantic import BaseModel

from feed.schemas.posts import PostResponse


class FeedResponse(BaseModel):
    items: list[PostResponse]
    next_cursor: str | None

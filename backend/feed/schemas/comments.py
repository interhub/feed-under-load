from typing import Literal

from pydantic import BaseModel

from feed.clients.comments_client import Comment


class CommentsResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    items: list[Comment]

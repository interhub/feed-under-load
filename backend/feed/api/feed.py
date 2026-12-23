from typing import Annotated

from fastapi import APIRouter, Query, Response

from feed.api.dependencies import (
    CurrentUser,
    RedisDependency,
    SessionDependency,
    SettingsDependency,
)
from feed.schemas.feed import FeedResponse
from feed.schemas.posts import PostResponse
from feed.services.cursor import CURSOR_MAX_CHARS
from feed.services.feed import read_feed

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50
PERSONAL_CACHE_CONTROL = "private, no-store"

router = APIRouter()


@router.get("/api/feed")
async def read_own_feed(
    response: Response,
    user: CurrentUser,
    session: SessionDependency,
    redis: RedisDependency,
    settings: SettingsDependency,
    cursor: Annotated[str | None, Query(max_length=CURSOR_MAX_CHARS)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> FeedResponse:
    page = await read_feed(session, redis, user.id, cursor, limit, settings.big_author_threshold)
    response.headers["Cache-Control"] = PERSONAL_CACHE_CONTROL
    return FeedResponse(
        items=[PostResponse.model_validate(post) for post in page.posts],
        next_cursor=page.next_cursor,
    )

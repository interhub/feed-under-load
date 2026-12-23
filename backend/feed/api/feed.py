from fastapi import APIRouter, Response

from feed.api.dependencies import (
    CurrentUser,
    RedisDependency,
    SessionDependency,
    SettingsDependency,
)
from feed.api.pagination import DEFAULT_PAGE_SIZE, PageCursor, PageLimit
from feed.schemas.feed import FeedResponse
from feed.schemas.posts import PostResponse
from feed.services.feed import read_feed

PERSONAL_CACHE_CONTROL = "private, no-store"

router = APIRouter()


@router.get("/api/feed")
async def read_own_feed(
    response: Response,
    user: CurrentUser,
    session: SessionDependency,
    redis: RedisDependency,
    settings: SettingsDependency,
    cursor: PageCursor = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
) -> FeedResponse:
    page = await read_feed(session, redis, user.id, cursor, limit, settings.big_author_threshold)
    response.headers["Cache-Control"] = PERSONAL_CACHE_CONTROL
    return FeedResponse(
        items=[PostResponse.model_validate(post) for post in page.posts],
        next_cursor=page.next_cursor,
    )

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.routing import APIRoute

from feed.api.dependencies import (
    CurrentUser,
    RedisDependency,
    SessionDependency,
)
from feed.api.pagination import DEFAULT_PAGE_SIZE, PageCursor, PageLimit
from feed.schemas.feed import FeedResponse
from feed.schemas.posts import PostResponse
from feed.services.feed import read_feed

PERSONAL_CACHE_CONTROL = "private, no-store"
# The Next.js server waits 1.5 s for the API; the rest is left for the transport
FEED_ANSWER_DEADLINE_SECONDS = 1.3

RouteHandler = Callable[[Request], Coroutine[Any, Any, Response]]


class FeedDeadlineRoute(APIRoute):
    """One deadline over the whole request: sign-in check, Redis part and PostgreSQL fallback.

    A request cut by it ends in TimeoutError, which the error handlers answer with 503.
    """

    def get_route_handler(self) -> RouteHandler:
        handle_request = super().get_route_handler()

        async def handle_within_deadline(request: Request) -> Response:
            async with asyncio.timeout(FEED_ANSWER_DEADLINE_SECONDS):
                return await handle_request(request)

        return handle_within_deadline


router = APIRouter(route_class=FeedDeadlineRoute)


@router.get("/api/feed")
async def read_own_feed(
    response: Response,
    user: CurrentUser,
    session: SessionDependency,
    redis: RedisDependency,
    cursor: PageCursor = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
) -> FeedResponse:
    page = await read_feed(session, redis, user.id, cursor, limit)
    response.headers["Cache-Control"] = PERSONAL_CACHE_CONTROL
    return FeedResponse(
        items=[PostResponse.model_validate(post) for post in page.posts],
        next_cursor=page.next_cursor,
    )

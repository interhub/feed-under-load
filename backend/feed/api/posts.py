from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Path, Query, Response

from feed.api.dependencies import CurrentUser, SessionDependency
from feed.api.pagination import DEFAULT_PAGE_SIZE, PageCursor, PageLimit
from feed.api.users import HANDLE_PATTERN
from feed.schemas.common import MAX_DATABASE_ID
from feed.schemas.feed import FeedResponse
from feed.schemas.posts import PostCreateRequest, PostResponse
from feed.services.posts import delete_post, get_post, publish_post, read_latest_posts

PUBLIC_CACHE_CONTROL = "public, s-maxage=30"
IDEMPOTENCY_KEY_MAX_CHARS = 64
IDEMPOTENCY_KEY_PATTERN = r"^[A-Za-z0-9_-]+$"

router = APIRouter()

PostId = Annotated[int, Path(gt=0, le=MAX_DATABASE_ID)]
IdempotencyKey = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=1,
        max_length=IDEMPOTENCY_KEY_MAX_CHARS,
        pattern=IDEMPOTENCY_KEY_PATTERN,
    ),
]


@router.get("/api/posts")
async def read_latest(
    response: Response,
    session: SessionDependency,
    cursor: PageCursor = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    author: Annotated[str | None, Query(pattern=HANDLE_PATTERN)] = None,
) -> FeedResponse:
    page = await read_latest_posts(session, cursor, limit, author)
    response.headers["Cache-Control"] = PUBLIC_CACHE_CONTROL
    return FeedResponse(
        items=[PostResponse.model_validate(post) for post in page.posts],
        next_cursor=page.next_cursor,
    )


@router.get("/api/posts/{post_id}")
async def read_post(post_id: PostId, session: SessionDependency) -> PostResponse:
    return PostResponse.model_validate(await get_post(session, post_id))


@router.post(
    "/api/posts",
    status_code=201,
    responses={
        200: {"model": PostResponse, "description": "Repeat: the post already published"},
        409: {"description": "The key was already used with another body"},
        410: {"description": "Repeat: the post published with this key is deleted"},
    },
)
async def create_post(
    body: PostCreateRequest,
    user: CurrentUser,
    session: SessionDependency,
    response: Response,
    idempotency_key: IdempotencyKey = None,
) -> PostResponse:
    result = await publish_post(
        session, user, body.text, body.media_url, body.category_ids, idempotency_key
    )
    if result.post.deleted_at is not None:
        raise HTTPException(status_code=410, detail="post_deleted")
    if not result.is_new:
        response.status_code = 200
    return PostResponse.model_validate(result.post)


@router.delete("/api/posts/{post_id}", status_code=204)
async def remove_post(post_id: PostId, user: CurrentUser, session: SessionDependency) -> None:
    await delete_post(session, post_id, user.id)

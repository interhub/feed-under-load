from typing import Annotated

from fastapi import APIRouter, Path

from feed.api.dependencies import CurrentUser, SessionDependency
from feed.schemas.common import MAX_DATABASE_ID
from feed.schemas.posts import PostCreateRequest, PostResponse
from feed.services.posts import delete_post, get_post, publish_post

router = APIRouter()

PostId = Annotated[int, Path(gt=0, le=MAX_DATABASE_ID)]


@router.get("/api/posts/{post_id}")
async def read_post(post_id: PostId, session: SessionDependency) -> PostResponse:
    return PostResponse.model_validate(await get_post(session, post_id))


@router.post("/api/posts", status_code=201)
async def create_post(
    body: PostCreateRequest, user: CurrentUser, session: SessionDependency
) -> PostResponse:
    post = await publish_post(session, user, body.text, body.media_url, body.category_ids)
    return PostResponse.model_validate(post)


@router.delete("/api/posts/{post_id}", status_code=204)
async def remove_post(post_id: PostId, user: CurrentUser, session: SessionDependency) -> None:
    await delete_post(session, post_id, user.id)

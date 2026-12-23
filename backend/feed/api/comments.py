from fastapi import APIRouter, Response

from feed.api.dependencies import CommentsClientDependency
from feed.api.posts import PostId
from feed.schemas.comments import CommentsResponse
from feed.services.comments import read_comments

OK_CACHE_CONTROL = "public, s-maxage=10"
UNAVAILABLE_CACHE_CONTROL = "public, s-maxage=2"

router = APIRouter()


@router.get("/api/posts/{post_id}/comments")
async def list_comments(
    post_id: PostId, response: Response, client: CommentsClientDependency
) -> CommentsResponse:
    result = await read_comments(client, post_id)
    response.headers["Cache-Control"] = (
        OK_CACHE_CONTROL if result.status == "ok" else UNAVAILABLE_CACHE_CONTROL
    )
    return CommentsResponse(status=result.status, items=list(result.items))

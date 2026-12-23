from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from feed.api.dependencies import CommentsClientDependency, SessionDependency
from feed.api.posts import PostId
from feed.schemas.comments import CommentsResponse
from feed.services.comments import read_comments

OK_CACHE_CONTROL = "public, s-maxage=10"
# A stored 503 would outlive the outage: nginx hands an expired entry to one more guest, and
# a new 503 never replaces the old one
UNAVAILABLE_CACHE_CONTROL = "no-store"

router = APIRouter()


@router.get("/api/posts/{post_id}/comments", response_model=CommentsResponse)
async def list_comments(
    post_id: PostId,
    response: Response,
    session: SessionDependency,
    client: CommentsClientDependency,
) -> CommentsResponse | JSONResponse:
    result = await read_comments(session, client, post_id)
    if result.status == "unavailable":
        # An error status keeps nginx from replacing a good cached copy with this answer
        return JSONResponse(
            status_code=503,
            content={"status": result.status},
            headers={"Cache-Control": UNAVAILABLE_CACHE_CONTROL},
        )
    response.headers["Cache-Control"] = OK_CACHE_CONTROL
    return CommentsResponse(status=result.status, items=list(result.items))

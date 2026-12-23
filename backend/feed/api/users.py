from typing import Annotated

from fastapi import APIRouter, Path

from feed.api.dependencies import SessionDependency, ViewerId
from feed.schemas.users import AuthorResponse, UserResponse
from feed.services.users import get_profile

router = APIRouter()

HANDLE_PATTERN = r"^[A-Za-z0-9_]{1,32}$"


@router.get("/api/users/{handle}")
async def read_user(
    handle: Annotated[str, Path(pattern=HANDLE_PATTERN)],
    session: SessionDependency,
    viewer_id: ViewerId,
) -> UserResponse:
    profile = await get_profile(session, handle, viewer_id)
    author = AuthorResponse.model_validate(profile.user)
    return UserResponse(
        **author.model_dump(),
        bio=profile.user.bio,
        cover_url=profile.user.cover_url,
        followers_count=profile.followers_count,
        is_following=profile.is_following,
    )

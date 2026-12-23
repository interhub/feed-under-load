from fastapi import APIRouter, Response

from feed.api.dependencies import SESSION_COOKIE_NAME, SessionDependency, SettingsDependency
from feed.schemas.session import SessionRequest
from feed.services.sessions import SESSION_MAX_AGE_SECONDS, sign_session
from feed.services.users import get_user

router = APIRouter()


@router.post("/api/session", status_code=204)
async def create_session(
    body: SessionRequest,
    response: Response,
    session: SessionDependency,
    settings: SettingsDependency,
) -> None:
    user = await get_user(session, body.user_id)
    response.set_cookie(
        SESSION_COOKIE_NAME,
        sign_session(settings.session_secret.get_secret_value(), user.id),
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
    )


@router.delete("/api/session", status_code=204)
async def delete_session(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE_NAME)

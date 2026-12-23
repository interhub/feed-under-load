from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from feed.clients.comments_client import CommentsClient
from feed.config import Settings
from feed.models.users import User
from feed.services.sessions import read_session
from feed.services.users import find_user

SESSION_COOKIE_NAME = "session"


def provide_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


async def provide_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


def provide_redis(request: Request) -> Redis:
    redis: Redis = request.app.state.redis
    return redis


def provide_comments_client(request: Request) -> CommentsClient:
    client: CommentsClient = request.app.state.comments_client
    return client


SettingsDependency = Annotated[Settings, Depends(provide_settings)]
RedisDependency = Annotated[Redis, Depends(provide_redis)]
CommentsClientDependency = Annotated[CommentsClient, Depends(provide_comments_client)]
SessionDependency = Annotated[AsyncSession, Depends(provide_session)]


def provide_viewer_id(
    settings: SettingsDependency,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)] = None,
) -> int | None:
    if token is None:
        return None
    return read_session(settings.session_secret.get_secret_value(), token)


ViewerId = Annotated[int | None, Depends(provide_viewer_id)]


async def provide_current_user(session: SessionDependency, viewer_id: ViewerId) -> User:
    user = None if viewer_id is None else await find_user(session, viewer_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


CurrentUser = Annotated[User, Depends(provide_current_user)]

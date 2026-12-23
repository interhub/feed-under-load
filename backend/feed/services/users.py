from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.users import User
from feed.repositories import follows, users
from feed.services.errors import NotFoundError


@dataclass(frozen=True)
class Profile:
    user: User
    is_following: bool


async def find_user(session: AsyncSession, user_id: int) -> User | None:
    return await users.get_by_id(session, user_id)


async def get_user(session: AsyncSession, user_id: int) -> User:
    user = await users.get_by_id(session, user_id)
    if user is None:
        raise NotFoundError("User not found")
    return user


async def get_profile(session: AsyncSession, handle: str, viewer_id: int | None) -> Profile:
    user = await users.get_by_handle(session, handle.lower())
    if user is None:
        raise NotFoundError("User not found")
    is_following = viewer_id is not None and await follows.is_following_author(
        session, viewer_id, user.id
    )
    return Profile(user=user, is_following=is_following)

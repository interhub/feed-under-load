from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.outbox import EventType
from feed.repositories import categories, follows, outbox, users
from feed.schemas.events import FollowPayload
from feed.schemas.follows import TargetType
from feed.services.errors import InvalidRequestError, NotFoundError


async def follow(
    session: AsyncSession,
    follower_id: int,
    target_type: TargetType,
    target_id: int,
    big_author_threshold: int,
) -> None:
    """Subscribe once; a repeated call changes nothing and emits no event."""
    if target_type is TargetType.AUTHOR:
        if target_id == follower_id:
            raise InvalidRequestError("You cannot follow yourself")
        if await users.get_by_id(session, target_id) is None:
            raise NotFoundError("Author not found")
        inserted = await follows.insert_author_follow(session, follower_id, target_id)
        if inserted:
            await users.add_followers(session, target_id, 1, big_author_threshold)
    else:
        if await categories.get_by_id(session, target_id) is None:
            raise NotFoundError("Category not found")
        inserted = await follows.insert_category_follow(session, follower_id, target_id)

    if inserted:
        _add_follow_event(session, EventType.FOLLOWED, follower_id, target_type, target_id)
    await session.commit()


async def unfollow(
    session: AsyncSession,
    follower_id: int,
    target_type: TargetType,
    target_id: int,
    big_author_threshold: int,
) -> None:
    if target_type is TargetType.AUTHOR:
        removed = await follows.delete_author_follow(session, follower_id, target_id)
        if removed:
            await users.add_followers(session, target_id, -1, big_author_threshold)
    else:
        removed = await follows.delete_category_follow(session, follower_id, target_id)

    if removed:
        _add_follow_event(session, EventType.UNFOLLOWED, follower_id, target_type, target_id)
    await session.commit()


def _add_follow_event(
    session: AsyncSession,
    event_type: EventType,
    follower_id: int,
    target_type: TargetType,
    target_id: int,
) -> None:
    outbox.add_event(
        session,
        event_type,
        FollowPayload(follower_id=follower_id, target_type=target_type, target_id=target_id),
    )

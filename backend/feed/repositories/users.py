from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import BigInteger, column, func, or_, select, update, values
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.follows import AuthorFollow
from feed.models.users import User


@dataclass(frozen=True)
class FollowersChange:
    """Net change of an audience and the highest point above the start it reached on the way."""

    user_id: int
    delta: int
    peak_delta: int


async def get_by_id(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def get_by_handle(session: AsyncSession, handle: str) -> User | None:
    return await session.scalar(select(User).where(User.handle == handle))


async def count_follow_rows(session: AsyncSession, author_id: int) -> int:
    statement = (
        select(func.count()).select_from(AuthorFollow).where(AuthorFollow.author_id == author_id)
    )
    return await session.scalar(statement) or 0


async def add_followers(
    session: AsyncSession, changes: Sequence[FollowersChange], big_author_threshold: int
) -> None:
    """Change the audiences; pull mode turns on in the same statement and never turns off."""
    if not changes:
        return
    user_ids = sorted(change.user_id for change in changes)
    # Rows are locked in id order first, so two relays sharing authors cannot deadlock
    await session.execute(
        select(User.id)
        .where(User.id.in_(user_ids))
        .order_by(User.id)
        .with_for_update(key_share=True)
    )
    change_rows = values(
        column("user_id", BigInteger),
        column("delta", BigInteger),
        column("peak_delta", BigInteger),
        name="changes",
    ).data([(change.user_id, change.delta, change.peak_delta) for change in changes])
    await session.execute(
        update(User)
        .where(User.id == change_rows.c.user_id)
        .values(
            followers_count=User.followers_count + change_rows.c.delta,
            pull_mode=or_(
                User.pull_mode,
                User.followers_count + change_rows.c.peak_delta > big_author_threshold,
            ),
        )
    )

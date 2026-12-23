from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from feed.models.posts import Post


async def get_visible(session: AsyncSession, post_id: int) -> Post | None:
    statement = (
        select(Post)
        .where(Post.id == post_id, Post.deleted_at.is_(None))
        .options(joinedload(Post.author), selectinload(Post.categories))
    )
    return await session.scalar(statement)


async def mark_deleted(session: AsyncSession, post_id: int, author_id: int) -> bool:
    """Soft-delete a live post of the author; False if there is no such post."""
    statement = (
        update(Post)
        .where(Post.id == post_id, Post.author_id == author_id, Post.deleted_at.is_(None))
        .values(deleted_at=func.now())
        .returning(Post.id)
    )
    return await session.scalar(statement) is not None

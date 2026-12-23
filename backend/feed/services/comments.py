from sqlalchemy.ext.asyncio import AsyncSession

from feed.clients.comments_client import CommentsClient, CommentsResult
from feed.repositories import posts
from feed.services.errors import NotFoundError


async def read_comments(
    session: AsyncSession, client: CommentsClient, post_id: int
) -> CommentsResult:
    # The transaction ends before the outgoing call: a slow neighbour must not hold
    # a database connection
    async with session.begin():
        is_visible = await posts.exists_visible(session, post_id)
    if not is_visible:
        raise NotFoundError("Post not found")
    return await client.fetch(post_id)

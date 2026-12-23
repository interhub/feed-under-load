from feed.clients.comments_client import CommentsClient, CommentsResult


async def read_comments(client: CommentsClient, post_id: int) -> CommentsResult:
    return await client.fetch(post_id)

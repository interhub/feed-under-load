"""What each event changes in the prepared feeds."""

from dataclasses import dataclass

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.repositories import feed_cache, follows, posts, redis_keys, users
from feed.schemas.events import FollowPayload, PostDeletedPayload, PostPublishedPayload
from feed.schemas.feed_position import FeedPosition
from feed.schemas.follows import TargetType

FOLLOWER_BATCH_SIZE = 1000
BACKFILL_POSTS_COUNT = 20


@dataclass(frozen=True)
class FanoutContext:
    redis: Redis
    session_factory: async_sessionmaker[AsyncSession]


async def spread_post(context: FanoutContext, payload: PostPublishedPayload) -> None:
    position = FeedPosition.of(payload.created_at, payload.post_id)
    await feed_cache.add_positions(context.redis, _source_keys(payload), [position])

    async with context.session_factory() as session:
        author = await users.get_by_id(session, payload.author_id)
        if author is None or author.pull_mode:
            return
        last_follower_id = 0
        while follower_ids := await follows.list_follower_ids(
            session, payload.author_id, last_follower_id, FOLLOWER_BATCH_SIZE
        ):
            active_ids = await feed_cache.filter_active_users(context.redis, follower_ids)
            await feed_cache.add_to_user_feeds(context.redis, active_ids, [position])
            last_follower_id = follower_ids[-1]


async def withdraw_post(context: FanoutContext, payload: PostDeletedPayload) -> None:
    """Drop the post from the shared sets; personal feeds hide it when they are read."""
    await feed_cache.remove_post(context.redis, _source_keys(payload), payload.post_id)


async def backfill_follow(context: FanoutContext, payload: FollowPayload) -> None:
    """Show recent posts of a newly followed small author in an active feed."""
    if payload.target_type is not TargetType.AUTHOR:
        return
    if not await feed_cache.filter_active_users(context.redis, [payload.follower_id]):
        return
    async with context.session_factory() as session:
        author = await users.get_by_id(session, payload.target_id)
        if author is None or author.pull_mode:
            return
        positions = await posts.list_latest_of_author(
            session, payload.target_id, BACKFILL_POSTS_COUNT
        )
    await feed_cache.add_to_user_feeds(context.redis, [payload.follower_id], positions)


async def forget_unfollowed(context: FanoutContext, payload: FollowPayload) -> None:
    """The personal feed may be full of the left source; rebuilding it brings older posts back."""
    await feed_cache.forget_user_feed(context.redis, payload.follower_id)


def _source_keys(payload: PostPublishedPayload | PostDeletedPayload) -> list[str]:
    return [
        redis_keys.author_source(payload.author_id),
        *(redis_keys.category_source(item) for item in payload.category_ids),
    ]

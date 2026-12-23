from datetime import UTC, datetime, timedelta

from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import Factory, add_user, feed_ids, insert_posts
from httpx import AsyncClient
from sqlalchemy import insert, update

from feed.models.follows import AuthorFollow
from feed.models.users import User
from feed.repositories import feed_cache, redis_keys
from feed.schemas.feed_position import FeedPosition
from feed.services.feed import PULL_SOURCES_PER_READ

BIG_SOURCES_COUNT = 300
BASE_TIME = datetime(2026, 1, 1, tzinfo=UTC)


async def test_feed_reads_only_the_most_recently_followed_pull_sources(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    author_ids = [
        await add_user(session_factory, f"big{number}") for number in range(BIG_SOURCES_COUNT)
    ]
    async with session_factory() as session, session.begin():
        await session.execute(
            update(User)
            .where(User.id.in_(author_ids))
            .values(followers_count=20_000, pull_mode=True)
        )
        # The follow order is the opposite of the post order, so recency of posts cannot pass
        await session.execute(
            insert(AuthorFollow),
            [
                {
                    "follower_id": world.reader_id,
                    "author_id": author_id,
                    "created_at": BASE_TIME + timedelta(seconds=number),
                }
                for number, author_id in enumerate(author_ids)
            ],
        )
    post_by_author: dict[int, int] = {}
    for number, author_id in enumerate(author_ids):
        published_at = BASE_TIME - timedelta(minutes=number)
        [post_id] = await insert_posts(session_factory, author_id, [published_at])
        post_by_author[author_id] = post_id
        source_key = redis_keys.author_source(author_id)
        position = FeedPosition.of(published_at, post_id)
        await feed_cache.add_positions(app.state.redis, [source_key], [position])
        await feed_cache.mark_source_loaded(app.state.redis, source_key)
    await sign_in(client, world.reader_id)

    ids = await feed_ids(client, limit=50)

    assert PULL_SOURCES_PER_READ == 200
    recent_authors = author_ids[BIG_SOURCES_COUNT - PULL_SOURCES_PER_READ :]
    assert ids == [post_by_author[author_id] for author_id in recent_authors]

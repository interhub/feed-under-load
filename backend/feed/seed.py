"""Demo data: content is written into an empty database, follows are ensured on each start."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.outbox import EventType
from feed.models.posts import Category, Post
from feed.models.users import User
from feed.repositories import outbox, users
from feed.schemas.events import PostPublishedPayload
from feed.schemas.follows import TargetType
from feed.seed_content import AUTHORS, CATEGORIES, DEMO_FOLLOWS, DEMO_USERS, POSTS
from feed.services.follows import follow

SEED_LOCK_ID = 710_001
BIG_AUTHOR_FOLLOWERS_COUNT = 15_000
POSTS_INTERVAL_MINUTES = 37
LARGE_PHOTO_POSTS_COUNT = 12
LARGE_PHOTO_WIDTH_PIXELS = 1600
SMALL_PHOTO_WIDTH_PIXELS = 960
AVATAR_WIDTH_PIXELS = 320
COVER_WIDTH_PIXELS = 1600
BIG_AUTHOR_HANDLE = AUTHORS[0][0]


async def seed_demo_data(session_factory: async_sessionmaker[AsyncSession]) -> None:
    await _add_content(session_factory)
    await _add_follows(session_factory)


async def _add_content(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session, session.begin():
        # Parallel starts wait here, then see the data of the first one
        await session.execute(select(func.pg_advisory_xact_lock(SEED_LOCK_ID)))
        if await users.get_by_handle(session, DEMO_USERS[0][0]) is not None:
            return

        authors = [_build_author(*fields) for fields in AUTHORS]
        session.add_all([_build_demo_user(*fields) for fields in DEMO_USERS])
        session.add_all(authors)
        categories = [Category(slug=slug, title=title) for slug, title in CATEGORIES]
        session.add_all(categories)
        await session.flush()
        await _add_posts(session, authors, categories)


async def _add_follows(session_factory: async_sessionmaker[AsyncSession]) -> None:
    """A repeated or parallel follow changes nothing, so an interrupted run is just repeated."""
    async with session_factory() as session:
        user_rows = await session.execute(select(User.handle, User.id))
        user_ids = {handle: user_id for handle, user_id in user_rows}
        # The database holds demo content with other authors: nobody to follow here
        if BIG_AUTHOR_HANDLE not in user_ids:
            return
        category_rows = await session.execute(select(Category.slug, Category.id))
        category_ids = {slug: category_id for slug, category_id in category_rows}
        for follower, authors, category in DEMO_FOLLOWS:
            follower_id = user_ids[follower]
            for author in authors:
                await follow(session, follower_id, TargetType.AUTHOR, user_ids[author])
            await follow(session, follower_id, TargetType.CATEGORY, category_ids[category])


def _build_demo_user(handle: str, name: str, bio: str) -> User:
    return User(handle=handle, name=name, bio=bio, avatar_url="")


def _build_author(handle: str, name: str, bio: str) -> User:
    slug = handle.replace("_", "-")
    is_big = handle == BIG_AUTHOR_HANDLE
    return User(
        handle=handle,
        name=name,
        bio=bio,
        avatar_url=f"/photos/avatar-{slug}-{AVATAR_WIDTH_PIXELS}.webp",
        cover_url=f"/photos/cover-{slug}-{COVER_WIDTH_PIXELS}.webp",
        followers_count=BIG_AUTHOR_FOLLOWERS_COUNT if is_big else 0,
        pull_mode=is_big,
    )


async def _add_posts(
    session: AsyncSession, authors: list[User], categories: list[Category]
) -> None:
    now = datetime.now(UTC)
    authors_by_handle = {author.handle: author for author in authors}
    categories_by_slug = {category.slug: category for category in categories}
    first_large_number = len(POSTS) - LARGE_PHOTO_POSTS_COUNT
    posts: list[Post] = []
    for number, content in enumerate(POSTS):
        is_large = number >= first_large_number
        width = LARGE_PHOTO_WIDTH_PIXELS if is_large else SMALL_PHOTO_WIDTH_PIXELS
        post = Post(
            author=authors_by_handle[content.author],
            text=f"{content.title}\n{content.body}",
            media_url=f"/photos/{content.photo}-{width}.webp",
            categories=[categories_by_slug[slug] for slug in content.categories],
            created_at=now - timedelta(minutes=(len(POSTS) - number) * POSTS_INTERVAL_MINUTES),
        )
        session.add(post)
        posts.append(post)
    await session.flush()

    for post in posts:
        outbox.add_event(
            session,
            EventType.POST_PUBLISHED,
            PostPublishedPayload(
                post_id=post.id,
                author_id=post.author.id,
                category_ids=sorted(category.id for category in post.categories),
                created_at=post.created_at,
            ),
        )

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
from feed.services.follows import follow

SEED_LOCK_ID = 710_001
BIG_AUTHOR_FOLLOWERS_COUNT = 15_000
POSTS_INTERVAL_MINUTES = 37

# handle, name, bio
DEMO_USERS = (
    ("anna", "Анна", "Читает про путешествия и еду."),
    ("boris", "Борис", "Любит прогулки и фотографии."),
    ("vera", "Вера", "Собирает идеи для выходных."),
)
AUTHORS = (
    ("mops_official", "Мопс Бублик", "Большой блог о маленьких радостях."),
    ("duck_walks", "Утка на прогулке", "Маршруты вдоль воды."),
    ("green_window", "Зелёное окно", "Растения на подоконнике."),
    ("slow_kitchen", "Неспешная кухня", "Простые домашние рецепты."),
    ("paper_trails", "Бумажные тропы", "Скетчи и заметки из поездок."),
    ("morning_run", "Утренняя пробежка", "Спорт без рекордов."),
)
BIG_AUTHOR_HANDLE = AUTHORS[0][0]
# demo user handle, followed author handles, followed category slug
DEMO_FOLLOWS = (
    ("anna", (BIG_AUTHOR_HANDLE, "slow_kitchen", "paper_trails"), "travel"),
    ("boris", (BIG_AUTHOR_HANDLE, "duck_walks", "morning_run"), "nature"),
    ("vera", (BIG_AUTHOR_HANDLE, "green_window", "paper_trails", "duck_walks"), "hobby"),
)
# slug, title
CATEGORIES = (
    ("nature", "Природа"),
    ("food", "Еда"),
    ("travel", "Путешествия"),
    ("hobby", "Хобби"),
)
POST_TEXTS = (
    "Туман над прудом и ни одного прохожего. Отличное начало дня.",
    "Испекли яблочный пирог. Корицы много не бывает.",
    "Нашли тихий маршрут через старый парк, всего сорок минут пешком.",
    "Первый росток базилика. Ждали две недели.",
    "Нарисовал вокзал, пока ждал поезд.",
    "Пять километров в спокойном темпе и горячий чай после.",
    "Суп из тыквы получился гуще, чем планировали, и это хорошо.",
    "Утки вернулись к мостику. Пересчитали: все на месте.",
)
POSTS_COUNT = 40


async def seed_demo_data(
    session_factory: async_sessionmaker[AsyncSession], big_author_threshold: int
) -> None:
    await _add_content(session_factory)
    await _add_follows(session_factory, big_author_threshold)


async def _add_content(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session, session.begin():
        # Parallel starts wait here, then see the data of the first one
        await session.execute(select(func.pg_advisory_xact_lock(SEED_LOCK_ID)))
        if await users.get_by_handle(session, DEMO_USERS[0][0]) is not None:
            return

        authors = [_build_user(*fields) for fields in AUTHORS]
        session.add_all([_build_user(*fields) for fields in DEMO_USERS])
        session.add_all(authors)
        categories = [Category(slug=slug, title=title) for slug, title in CATEGORIES]
        session.add_all(categories)
        await session.flush()
        await _add_posts(session, authors, categories)


async def _add_follows(
    session_factory: async_sessionmaker[AsyncSession], big_author_threshold: int
) -> None:
    """A repeated or parallel follow changes nothing, so an interrupted run is just repeated."""
    async with session_factory() as session:
        user_rows = await session.execute(select(User.handle, User.id))
        user_ids = {handle: user_id for handle, user_id in user_rows}
        category_rows = await session.execute(select(Category.slug, Category.id))
        category_ids = {slug: category_id for slug, category_id in category_rows}
        for follower, authors, category in DEMO_FOLLOWS:
            follower_id = user_ids[follower]
            for author in authors:
                await follow(
                    session, follower_id, TargetType.AUTHOR, user_ids[author], big_author_threshold
                )
            await follow(
                session,
                follower_id,
                TargetType.CATEGORY,
                category_ids[category],
                big_author_threshold,
            )


def _build_user(handle: str, name: str, bio: str) -> User:
    is_big = handle == BIG_AUTHOR_HANDLE
    return User(
        handle=handle,
        name=name,
        bio=bio,
        avatar_url=f"https://picsum.photos/seed/{handle}/200/200",
        followers_count=BIG_AUTHOR_FOLLOWERS_COUNT if is_big else 0,
        pull_mode=is_big,
    )


async def _add_posts(
    session: AsyncSession, authors: list[User], categories: list[Category]
) -> None:
    now = datetime.now(UTC)
    posts: list[Post] = []
    for number in range(POSTS_COUNT):
        chosen = [categories[number % len(categories)]]
        if number % 3 == 0:
            chosen.append(categories[(number + 1) % len(categories)])
        post = Post(
            author=authors[number % len(authors)],
            text=POST_TEXTS[number % len(POST_TEXTS)],
            media_url=f"https://picsum.photos/seed/post-{number + 1}/800/600",
            categories=chosen,
            created_at=now - timedelta(minutes=(POSTS_COUNT - number) * POSTS_INTERVAL_MINUTES),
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

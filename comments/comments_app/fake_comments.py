from datetime import UTC, datetime, timedelta

from pydantic import BaseModel

COMMENTS_PER_POST = 3
COMMENT_IDS_PER_POST = 10
COMMENT_GAP_MINUTES = 7
START_SPREAD_HOURS = 1000
TEXT_SHIFT_PER_POST = 3
FIRST_COMMENT_AT = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
AUTHOR_NAMES = ("Мопс Боря", "Утка Дуся", "Ёж Фёдор", "Кот Семён", "Лиса Алиса")
TEXTS = (
    "Отличный пост, спасибо!",
    "Забираю в закладки.",
    "Жду продолжения.",
    "Очень полезная заметка.",
    "Перешлю друзьям.",
)


class Comment(BaseModel):
    id: int
    author_name: str
    text: str
    created_at: datetime


def build_comments(post_id: int) -> list[Comment]:
    """Return the same comments for the same post on every call."""
    started_at = FIRST_COMMENT_AT + timedelta(hours=post_id % START_SPREAD_HOURS)
    return [
        Comment(
            id=post_id * COMMENT_IDS_PER_POST + index,
            author_name=AUTHOR_NAMES[(post_id + index) % len(AUTHOR_NAMES)],
            text=TEXTS[(post_id * TEXT_SHIFT_PER_POST + index) % len(TEXTS)],
            created_at=started_at + timedelta(minutes=index * COMMENT_GAP_MINUTES),
        )
        for index in range(1, COMMENTS_PER_POST + 1)
    ]

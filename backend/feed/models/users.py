from sqlalchemy import false, text
from sqlalchemy.orm import Mapped, mapped_column

from feed.models.base import Base, CreatedAtMixin


class User(CreatedAtMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    handle: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    bio: Mapped[str]
    avatar_url: Mapped[str]
    cover_url: Mapped[str | None]
    followers_count: Mapped[int] = mapped_column(server_default=text("0"))
    # Set once the audience passes the big author threshold and never cleared, so that
    # an author hovering around the threshold does not switch the way posts reach readers
    pull_mode: Mapped[bool] = mapped_column(server_default=false())

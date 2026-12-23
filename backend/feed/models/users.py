from sqlalchemy import text
from sqlalchemy.orm import Mapped, mapped_column

from feed.models.base import Base, CreatedAtMixin


class User(CreatedAtMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    handle: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    bio: Mapped[str]
    avatar_url: Mapped[str]
    followers_count: Mapped[int] = mapped_column(server_default=text("0"))

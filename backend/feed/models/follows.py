from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from feed.models.base import Base, CreatedAtMixin


class AuthorFollow(CreatedAtMixin, Base):
    __tablename__ = "author_follows"
    __table_args__ = (CheckConstraint("follower_id <> author_id", name="not_self"),)

    follower_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)


class CategoryFollow(CreatedAtMixin, Base):
    __tablename__ = "category_follows"

    follower_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id"), primary_key=True, index=True
    )

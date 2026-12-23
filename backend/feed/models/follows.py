from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from feed.models.base import Base, CreatedAtMixin


class AuthorFollow(CreatedAtMixin, Base):
    __tablename__ = "author_follows"
    __table_args__ = (
        CheckConstraint("follower_id <> author_id", name="not_self"),
        # Followers of one author are read in batches ordered by follower id
        Index("ix_author_follows_author_id_follower_id", "author_id", "follower_id"),
    )

    follower_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)


class CategoryFollow(CreatedAtMixin, Base):
    __tablename__ = "category_follows"

    follower_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id"), primary_key=True, index=True
    )

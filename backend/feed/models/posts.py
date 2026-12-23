from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Index, Table, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from feed.models.base import Base, CreatedAtMixin
from feed.models.users import User


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]


post_categories = Table(
    "post_categories",
    Base.metadata,
    Column("post_id", ForeignKey("posts.id"), primary_key=True),
    Column("category_id", ForeignKey("categories.id"), primary_key=True),
    # Filled from posts.created_at by a database trigger on insert
    Column("post_created_at", DateTime(timezone=True), nullable=False),
    Index(
        "ix_post_categories_category_id_post_created_at_post_id",
        "category_id",
        text("post_created_at DESC"),
        text("post_id DESC"),
    ),
)


class Post(CreatedAtMixin, Base):
    __tablename__ = "posts"
    __table_args__ = (
        Index(
            "ix_posts_author_id_created_at_id",
            "author_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
        Index("ix_posts_created_at_id", text("created_at DESC"), text("id DESC")),
        Index(
            "ix_posts_author_id_idempotency_key",
            "author_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str]
    media_url: Mapped[str]
    deleted_at: Mapped[datetime | None]
    idempotency_key: Mapped[str | None]

    author: Mapped[User] = relationship(lazy="raise")
    categories: Mapped[list[Category]] = relationship(
        secondary=post_categories, lazy="raise", order_by=Category.id
    )

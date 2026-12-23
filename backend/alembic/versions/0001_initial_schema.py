"""Initial schema of the feed service.

Revision ID: 0001
Revises:
Create Date: 2026-12-23
"""

from collections.abc import Sequence
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _created_at() -> sa.Column[datetime]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _reference(name: str, table: str, *, primary_key: bool = False) -> sa.Column[int]:
    return sa.Column(
        name,
        sa.BigInteger,
        sa.ForeignKey(f"{table}.id"),
        primary_key=primary_key,
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("handle", sa.String, nullable=False),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("bio", sa.String, nullable=False),
        sa.Column("avatar_url", sa.String, nullable=False),
        sa.Column("followers_count", sa.BigInteger, server_default=sa.text("0"), nullable=False),
        _created_at(),
        sa.UniqueConstraint("handle"),
    )
    op.create_table(
        "categories",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("slug", sa.String, nullable=False),
        sa.Column("title", sa.String, nullable=False),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "posts",
        sa.Column("id", sa.BigInteger, primary_key=True),
        _reference("author_id", "users"),
        sa.Column("text", sa.String, nullable=False),
        sa.Column("media_url", sa.String, nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        _created_at(),
    )
    op.create_index(
        "ix_posts_author_id_created_at_id",
        "posts",
        ["author_id", sa.text("created_at DESC"), "id"],
    )
    op.create_table(
        "post_categories",
        _reference("post_id", "posts", primary_key=True),
        _reference("category_id", "categories", primary_key=True),
    )
    op.create_index(
        "ix_post_categories_category_id_post_id", "post_categories", ["category_id", "post_id"]
    )
    op.create_table(
        "author_follows",
        _reference("follower_id", "users", primary_key=True),
        _reference("author_id", "users", primary_key=True),
        _created_at(),
        sa.CheckConstraint("follower_id <> author_id", name="not_self"),
    )
    op.create_index("ix_author_follows_author_id", "author_follows", ["author_id"])
    op.create_table(
        "category_follows",
        _reference("follower_id", "users", primary_key=True),
        _reference("category_id", "categories", primary_key=True),
        _created_at(),
    )
    op.create_index("ix_category_follows_category_id", "category_follows", ["category_id"])
    op.create_table(
        "outbox",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("event_id", sa.Uuid, server_default=sa.func.gen_random_uuid(), nullable=False),
        sa.Column("type", sa.String, nullable=False),
        sa.Column("payload", postgresql.JSONB, nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        _created_at(),
        sa.UniqueConstraint("event_id"),
    )
    op.create_index(
        "ix_outbox_unpublished_id",
        "outbox",
        ["id"],
        postgresql_where=sa.text("published_at IS NULL"),
    )


def downgrade() -> None:
    for table in (
        "outbox",
        "category_follows",
        "author_follows",
        "post_categories",
        "posts",
        "categories",
        "users",
    ):
        op.drop_table(table)

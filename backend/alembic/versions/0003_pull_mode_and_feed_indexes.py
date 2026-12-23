"""Sticky pull mode of authors and indexes of the feed fallback queries.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The default big author threshold; authors already above it start in pull mode
BIG_AUTHOR_THRESHOLD_FOLLOWERS = 10_000

COPY_CREATED_AT_FUNCTION = """
CREATE FUNCTION post_categories_copy_created_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    SELECT created_at INTO NEW.post_created_at FROM posts WHERE id = NEW.post_id;
    RETURN NEW;
END
$$
"""
COPY_CREATED_AT_TRIGGER = """
CREATE TRIGGER post_categories_copy_created_at
BEFORE INSERT ON post_categories
FOR EACH ROW EXECUTE FUNCTION post_categories_copy_created_at()
"""


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("pull_mode", sa.Boolean, server_default=sa.false(), nullable=False),
    )
    op.execute(
        sa.text("UPDATE users SET pull_mode = true WHERE followers_count > :threshold").bindparams(
            threshold=BIG_AUTHOR_THRESHOLD_FOLLOWERS
        )
    )

    # A copy of the post time lets the newest posts of a category be read from one index
    op.add_column("post_categories", sa.Column("post_created_at", sa.DateTime(timezone=True)))
    op.execute(
        "UPDATE post_categories SET post_created_at = posts.created_at "
        "FROM posts WHERE posts.id = post_categories.post_id"
    )
    op.alter_column("post_categories", "post_created_at", nullable=False)
    op.execute(COPY_CREATED_AT_FUNCTION)
    op.execute(COPY_CREATED_AT_TRIGGER)
    op.create_index(
        "ix_post_categories_category_id_post_created_at_post_id",
        "post_categories",
        ["category_id", sa.text("post_created_at DESC"), sa.text("post_id DESC")],
    )
    op.drop_index("ix_post_categories_category_id_post_id", table_name="post_categories")

    op.create_index(
        "ix_author_follows_author_id_follower_id", "author_follows", ["author_id", "follower_id"]
    )
    op.drop_index("ix_author_follows_author_id", table_name="author_follows")


def downgrade() -> None:
    op.create_index("ix_author_follows_author_id", "author_follows", ["author_id"])
    op.drop_index("ix_author_follows_author_id_follower_id", table_name="author_follows")
    op.create_index(
        "ix_post_categories_category_id_post_id", "post_categories", ["category_id", "post_id"]
    )
    op.drop_index(
        "ix_post_categories_category_id_post_created_at_post_id", table_name="post_categories"
    )
    op.execute("DROP TRIGGER post_categories_copy_created_at ON post_categories")
    op.execute("DROP FUNCTION post_categories_copy_created_at()")
    op.drop_column("post_categories", "post_created_at")
    op.drop_column("users", "pull_mode")

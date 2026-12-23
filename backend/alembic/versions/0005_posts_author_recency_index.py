"""Index of the newest posts of one author in feed order.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX_NAME = "ix_posts_author_id_created_at_id"


def upgrade() -> None:
    # Feeds order by time and then by id, both newest first; an ascending id made the planner
    # walk the recency index of all posts instead of the posts of one author
    op.drop_index(INDEX_NAME, table_name="posts")
    op.create_index(
        INDEX_NAME, "posts", ["author_id", sa.text("created_at DESC"), sa.text("id DESC")]
    )


def downgrade() -> None:
    op.drop_index(INDEX_NAME, table_name="posts")
    op.create_index(INDEX_NAME, "posts", ["author_id", sa.text("created_at DESC"), "id"])

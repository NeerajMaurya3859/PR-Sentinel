"""Persistent GitHub user registry for product analytics."""
from alembic import op
import sqlalchemy as sa
revision = "0006"
down_revision = "0005"

def upgrade():
    op.create_table(
        "app_users",
        sa.Column("github_user_id", sa.BigInteger(), primary_key=True),
        sa.Column("login", sa.String(100), nullable=False),
        sa.Column("avatar_url", sa.String(300), nullable=True),
        sa.Column("repository_ids", sa.JSON(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_app_users_last_seen_at", "app_users", ["last_seen_at"])

def downgrade():
    op.drop_index("ix_app_users_last_seen_at", table_name="app_users")
    op.drop_table("app_users")

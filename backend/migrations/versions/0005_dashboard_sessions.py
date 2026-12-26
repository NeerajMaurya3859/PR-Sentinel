"""dashboard sessions"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"


def upgrade():
    op.create_table("dashboard_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("github_user_id", sa.BigInteger, nullable=False),
        sa.Column("login", sa.String(100), nullable=False),
        sa.Column("avatar_url", sa.String(300)),
        sa.Column("repository_ids", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table("dashboard_sessions")

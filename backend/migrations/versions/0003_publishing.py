"""risk level and publishing state"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"

RUN_COLUMNS = [("risk_level", sa.String(10)), ("publish_status", sa.String(12)),
               ("publish_error", sa.String(300)), ("check_run_id", sa.BigInteger),
               ("review_id", sa.BigInteger)]


def upgrade():
    for name, kind in RUN_COLUMNS:
        op.add_column("analysis_runs", sa.Column(name, kind))
    op.add_column("findings", sa.Column("comment_line", sa.Integer))


def downgrade():
    op.drop_column("findings", "comment_line")
    for name, _ in RUN_COLUMNS:
        op.drop_column("analysis_runs", name)

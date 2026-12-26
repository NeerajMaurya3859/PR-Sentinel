"""scanner results, findings, run summary"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("analysis_runs", sa.Column("summary", sa.JSON))
    op.add_column("analysis_runs", sa.Column("error", sa.String(300)))
    op.create_table("scanner_results",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("run_id", sa.Integer, sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scanner", sa.String(30), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("finding_count", sa.Integer, nullable=False),
        sa.Column("error", sa.String(300)))
    op.create_index("ix_scanner_results_run_id", "scanner_results", ["run_id"])
    op.create_table("findings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("run_id", sa.Integer, sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("rule_id", sa.String(120), nullable=False),
        sa.Column("severity", sa.String(10), nullable=False),
        sa.Column("file_path", sa.String(300), nullable=False),
        sa.Column("line", sa.Integer, nullable=False),
        sa.Column("end_line", sa.Integer, nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("in_diff", sa.Boolean))
    op.create_index("ix_findings_run_id", "findings", ["run_id"])


def downgrade():
    op.drop_table("findings")
    op.drop_table("scanner_results")
    op.drop_column("analysis_runs", "error")
    op.drop_column("analysis_runs", "summary")

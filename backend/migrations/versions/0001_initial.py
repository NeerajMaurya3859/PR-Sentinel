"""initial tables"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def _now(name):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _time(name):
    return sa.Column(name, sa.DateTime(timezone=True))


def upgrade():
    op.create_table("installations",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=False),
        _now("created_at"))
    op.create_table("repositories",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=False),
        sa.Column("installation_id", sa.BigInteger, sa.ForeignKey("installations.id"), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("private", sa.Boolean, nullable=False))
    op.create_index("ix_repositories_installation_id", "repositories", ["installation_id"])
    op.create_table("pull_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("repository_id", sa.BigInteger, sa.ForeignKey("repositories.id"), nullable=False),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.UniqueConstraint("repository_id", "number"))
    op.create_table("analysis_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("pull_request_id", sa.Integer, sa.ForeignKey("pull_requests.id"), nullable=False),
        sa.Column("base_sha", sa.String(40), nullable=False),
        sa.Column("head_sha", sa.String(40), nullable=False),
        sa.Column("analysis_version", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        _now("created_at"), _time("enqueued_at"), _time("started_at"), _time("finished_at"),
        sa.UniqueConstraint("pull_request_id", "head_sha", "analysis_version"))
    op.create_index("ix_analysis_runs_status", "analysis_runs", ["status"])
    op.create_table("webhook_deliveries",
        sa.Column("delivery_id", sa.String(64), primary_key=True),
        sa.Column("event", sa.String(40), nullable=False),
        _now("received_at"))
    op.create_table("audit_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("event_type", sa.String(60), nullable=False),
        sa.Column("details", sa.JSON, nullable=False),
        _now("created_at"))


def downgrade():
    for table in ("audit_events", "webhook_deliveries", "analysis_runs",
                  "pull_requests", "repositories", "installations"):
        op.drop_table(table)

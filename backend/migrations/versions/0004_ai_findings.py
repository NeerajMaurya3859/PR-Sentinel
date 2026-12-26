"""AI finding details"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"

COLUMNS = [("confidence", 10), ("evidence", 300), ("impact", 500), ("suggestion", 500)]


def upgrade():
    for name, length in COLUMNS:
        op.add_column("findings", sa.Column(name, sa.String(length)))


def downgrade():
    for name, _ in COLUMNS:
        op.drop_column("findings", name)

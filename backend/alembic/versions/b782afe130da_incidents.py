"""Incident evidence and dry-run review history."""
from alembic import op
import sqlalchemy as sa

revision = "b782afe130da"
down_revision = "31a6e28c3603"


def upgrade():
    op.create_table(
        "incidents",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column("check_id", sa.UUID, sa.ForeignKey("monitoring_checks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("target", sa.String(2600), nullable=False),
        sa.Column("evidence", sa.JSON, nullable=False),
        sa.Column("recommendation", sa.String(500), nullable=False),
        sa.Column("analysis", sa.String(1500)),
        sa.Column("decision", sa.String(12)),
        sa.Column("reviewer", sa.UUID),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("one_active_incident", "incidents", ["check_id"], unique=True,
                    postgresql_where=sa.text("resolved_at IS NULL"),
                    sqlite_where=sa.text("resolved_at IS NULL"))


def downgrade():
    op.drop_table("incidents")

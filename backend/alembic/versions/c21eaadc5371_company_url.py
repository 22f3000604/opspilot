"""Store an optional company website separately from application endpoints."""
from alembic import op
import sqlalchemy as sa

revision = "c21eaadc5371"
down_revision = "0c12e3e70de5"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("organizations", sa.Column("company_url", sa.String(2048), nullable=True))


def downgrade():
    op.drop_column("organizations", "company_url")

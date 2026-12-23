"""Optional non-text retrieval dimensions. Historical methods remain unknown."""
from alembic import op
import sqlalchemy as sa

revision = "0003_retrieval"
down_revision = "0002_chat_events"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("chat_event", sa.Column("method", sa.String(12)))
    op.add_column("chat_event", sa.Column("input_language", sa.String(10)))


def downgrade():
    raise RuntimeError("Restore a verified pre-upgrade copy to preserve event metadata.")

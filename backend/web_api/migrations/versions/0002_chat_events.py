"""Add chat events, feedback links and optional source metadata without rebuilding tables."""
import sqlalchemy as sa
from alembic import op

revision = "0002_chat_events"
down_revision = "0001_preserve_legacy"
branch_labels = None
depends_on = None


def upgrade():
    for column in (
        sa.Column("source_title", sa.String(250)),
        sa.Column("source_url", sa.String(2048)),
        sa.Column("reviewed_at", sa.DateTime()),
        sa.Column("review_status", sa.String(20), nullable=False, server_default="unreviewed"),
        sa.Column("content_version", sa.Integer(), nullable=False, server_default="1"),
    ):
        op.add_column("health_knowledge", column)
    op.create_table(
        "chat_event",
        sa.Column("interaction_id", sa.String(36), primary_key=True),
        sa.Column("owner_ref", sa.String(64), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
        sa.Column("language", sa.String(10), nullable=False),
        sa.Column("intent", sa.String(40)),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("knowledge_id", sa.Integer(), sa.ForeignKey("health_knowledge.id", ondelete="SET NULL")),
        sa.Column("content_version", sa.Integer()),
        sa.CheckConstraint("outcome IN ('answered','unsupported','clarification','failed')", name="ck_chat_outcome"),
        sa.CheckConstraint("latency_ms >= 0", name="ck_chat_latency"),
    )
    op.create_index("ix_chat_event_timestamp", "chat_event", ["timestamp"])
    # SQLite supports a nullable inline reference in ADD COLUMN. Leave historic ratings unlinked.
    op.execute("ALTER TABLE chat_feedback ADD COLUMN interaction_id VARCHAR(36) REFERENCES chat_event (interaction_id)")
    op.create_index("ix_chat_feedback_interaction_id", "chat_feedback", ["interaction_id"], unique=True)


def downgrade():
    raise RuntimeError("Restore the verified pre-upgrade backup to avoid dropping chat events.")

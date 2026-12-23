"""Add private retention, revocable sessions and versioned review records."""
import hmac

import sqlalchemy as sa
from flask import current_app
from alembic import op

revision = "0004_product"
down_revision = "0003_retrieval"
branch_labels = depends_on = None


def upgrade():
    for key in ("account_key", "session_key"):
        op.add_column("user", sa.Column(key, sa.String(64)))
        op.execute(f"UPDATE user SET {key}=lower(hex(randomblob(32)))")
    # Keep Phase 3 usage linked to existing owners without rewriting events.
    # New and re-created accounts always receive random keys, even on ID reuse.
    connection = op.get_bind()
    secret = current_app.config["SECRET_KEY"]
    for user_id in connection.execute(sa.text("SELECT id FROM user")).scalars().all():
        key = hmac.new(secret.encode() if isinstance(secret, str) else secret,
                       f"owner:{user_id}".encode(), "sha256").hexdigest()
        connection.execute(sa.text("UPDATE user SET account_key=:key WHERE id=:user_id"),
                           {"key": key, "user_id": user_id})
    op.add_column("user", sa.Column("history_days", sa.Integer(), nullable=False, server_default="0"))
    for key in ("record_key", "editor_key", "reviewer_key"):
        op.add_column("health_knowledge", sa.Column(key, sa.String(64)))
    op.execute("UPDATE health_knowledge SET record_key=lower(hex(randomblob(32)))")
    op.create_table("knowledge_change",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("record_key", sa.String(64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("actor_key", sa.String(64)),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("created", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("record_key","version", name="uq_record_version"))
    op.create_table("conversation",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created", sa.DateTime(), nullable=False),
        sa.Column("expires", sa.DateTime(), nullable=False))
    op.create_index("ix_conversation_expires", "conversation", ["expires"])
    op.create_table("saved_turn",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversation.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created", sa.DateTime(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("replies", sa.JSON(), nullable=False),
        sa.Column("record_key", sa.String(64)),
        sa.Column("version", sa.Integer()))
    op.create_index("ix_saved_turn_conversation_id","saved_turn",["conversation_id"])
    op.create_table("topic_count", sa.Column("day", sa.Date(), primary_key=True),
                    sa.Column("topic",sa.String(100),primary_key=True), sa.Column("requests",sa.Integer(),nullable=False))


def downgrade():
    raise RuntimeError("Restore a verified backup to avoid dropping private data or review history.")

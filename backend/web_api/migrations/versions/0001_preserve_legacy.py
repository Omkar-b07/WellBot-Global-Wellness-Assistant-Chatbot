"""Create the initial schema or copy the legacy SQLite tables without dropping them."""
from datetime import date
from decimal import Decimal, InvalidOperation

from alembic import op
import sqlalchemy as sa

revision = "0001_preserve_legacy"
down_revision = None
branch_labels = None
depends_on = None


def create_tables():
    users = op.create_table(
        "user",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(120), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("preferred_language", sa.String(10), nullable=False),
        sa.Column("age_group", sa.String(20)),
        sa.Column("is_admin", sa.Boolean, nullable=False),
    )
    knowledge = op.create_table(
        "health_knowledge",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("intent", sa.String(100), nullable=False),
        sa.Column("entity", sa.String(100), nullable=False),
        sa.Column("response_en", sa.Text, nullable=False),
        sa.Column("response_hi", sa.Text, nullable=False),
        sa.UniqueConstraint("intent", "entity", name="uq_knowledge_key"),
    )
    wellness = op.create_table(
        "user_wellness_data",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("UserID", sa.Integer, nullable=False),
        sa.Column("Date", sa.Date, nullable=False),
        sa.Column("Steps", sa.Integer),
        sa.Column("CaloriesBurned", sa.Integer),
        sa.Column("DistanceKm", sa.Numeric(12, 2)),
        sa.Column("SleepHours", sa.Numeric(12, 2)),
        sa.Column("HeartRate", sa.Integer),
        sa.Column("FoodItem", sa.String),
        sa.Column("CaloriesIntake", sa.Integer),
        sa.Column("Protein_g", sa.Numeric(12, 2)),
        sa.Column("Fat_g", sa.Numeric(12, 2)),
        sa.Column("Carbs_g", sa.Numeric(12, 2)),
        sa.Column("WaterIntake_L", sa.Numeric(12, 2)),
        sa.Column("Mood", sa.String),
        sa.Column("Recommendation", sa.Text),
    )
    op.create_index("ix_wellness_subject_date", wellness.name, ["UserID", "Date"])
    feedback = op.create_table(
        "chat_feedback",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.Column("user_message", sa.Text, nullable=False),
        sa.Column("bot_response", sa.Text, nullable=False),
        sa.Column("rating", sa.String(10), nullable=False),
        sa.Column("comment", sa.Text),
        sa.Column("timestamp", sa.DateTime),
        sa.CheckConstraint("rating IN ('good', 'bad')", name="ck_feedback_rating"),
    )
    op.create_index("ix_chat_feedback_user_id", feedback.name, ["user_id"])
    return users, knowledge, wellness, feedback


def convert(table, source):
    row = dict(source)
    if table.name == "health_knowledge":
        for key in ("intent", "entity"):
            row[key] = row[key].strip().lower()
            if not row[key]:
                raise ValueError()
    elif table.name == "user":
        row["email"] = row["email"].strip().lower()
    elif table.name == "chat_feedback":
        row["user_id"] = int(row["user_id"])
    elif table.name == "user_wellness_data":
        for column in table.columns:
            value = row.get(column.name)
            if value is None:
                continue
            if isinstance(column.type, sa.Integer):
                row[column.name] = int(str(value))
            elif isinstance(column.type, sa.Numeric):
                number = Decimal(str(value))
                if not number.is_finite() or abs(number) >= 10**10 or number != number.quantize(Decimal("0.01")):
                    raise ValueError()
                row[column.name] = number
            elif isinstance(column.type, sa.Date):
                row[column.name] = date.fromisoformat(str(value))
    return row


def copy_records(conn, old, new):
    # Refuse unknown legacy layouts instead of silently dropping data.
    columns = set(new.c.keys())
    if set(old.c.keys()) not in (columns, columns - {"id"}):
        raise RuntimeError(f"Unexpected columns in {old.name}. Review before upgrading.")
    query = sa.select(old).order_by(sa.literal_column("rowid"))
    try:
        for rows in conn.execute(query).mappings().partitions(1000):
            conn.execute(new.insert(), [convert(new, row) for row in rows])
    except (sa.exc.SQLAlchemyError, ValueError, TypeError, AttributeError, InvalidOperation):
        raise RuntimeError(
            f"Invalid or conflicting records in {old.name}. Review data before retrying."
        ) from None
    if conn.scalar(sa.select(sa.func.count()).select_from(old)) != conn.scalar(
        sa.select(sa.func.count()).select_from(new)
    ):
        raise RuntimeError(f"Record count mismatch in {new.name}.")


def upgrade():
    conn = op.get_bind()
    existing = set(sa.inspect(conn).get_table_names())
    tables = ("user", "health_knowledge", "user_wellness_data", "chat_feedback")
    if existing.intersection(tables) and conn.dialect.name != "sqlite":
        raise RuntimeError("Legacy upgrades require SQLite. Do not overwrite an existing database.")
    for name in tables:
        if "archive_v1_" + name in existing:
            raise RuntimeError("Legacy archive already exists. Verify database revision first.")
    for name in tables:
        if name in existing:
            op.rename_table(name, "archive_v1_" + name)
    metadata = sa.MetaData()
    for table in create_tables():
        if table.name in existing:
            old = sa.Table("archive_v1_" + table.name, metadata, autoload_with=conn)
            copy_records(conn, old, table)
    if conn.dialect.name == "sqlite" and conn.exec_driver_sql("PRAGMA foreign_key_check").first():
        raise RuntimeError("Foreign key validation failed.")


def downgrade():
    raise RuntimeError("This migration preserves data. Restore a verified backup to a new path instead.")

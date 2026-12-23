"""Application tables. A dataset UserID is independent of a login account."""
import sqlite3
from secrets import token_hex
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(connection, _):
    if isinstance(connection, sqlite3.Connection):
        connection.execute("PRAGMA foreign_keys=ON")


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_key = db.Column(db.String(64), default=lambda: token_hex(32))
    session_key = db.Column(db.String(64), default=lambda: token_hex(32))
    history_days = db.Column(db.Integer, nullable=False, server_default="0")
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    preferred_language = db.Column(db.String(10), default="en", nullable=False)
    age_group = db.Column(db.String(20))
    is_admin = db.Column(db.Boolean, default=False, nullable=False)


class HealthKnowledge(db.Model):
    __tablename__ = "health_knowledge"
    __table_args__ = (
        db.UniqueConstraint("intent", "entity", name="uq_knowledge_key"),
    )
    id = db.Column(db.Integer, primary_key=True)
    intent = db.Column(db.String(100), nullable=False)
    entity = db.Column(db.String(100), nullable=False)
    record_key = db.Column(db.String(64), default=lambda: token_hex(32))
    editor_key = db.Column(db.String(64))
    reviewer_key = db.Column(db.String(64))
    response_en = db.Column(db.Text, nullable=False)
    response_hi = db.Column(db.Text, nullable=False)
    source_title = db.Column(db.String(250))
    source_url = db.Column(db.String(2048))
    reviewed_at = db.Column(db.DateTime)
    review_status = db.Column(db.String(20), nullable=False, server_default="unreviewed")
    content_version = db.Column(db.Integer, nullable=False, server_default="1")


class ChatEvent(db.Model):
    __table_args__ = (
        db.CheckConstraint("outcome IN ('answered','unsupported','clarification','failed')", name="ck_chat_outcome"),
        db.CheckConstraint("latency_ms >= 0", name="ck_chat_latency"),
    )
    interaction_id = db.Column(db.String(36), primary_key=True)
    owner_ref = db.Column(db.String(64), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, index=True)
    language = db.Column(db.String(10), nullable=False)
    intent = db.Column(db.String(40))
    outcome = db.Column(db.String(20), nullable=False)
    method = db.Column(db.String(12))
    input_language = db.Column(db.String(10))
    latency_ms = db.Column(db.Integer, nullable=False)
    knowledge_id = db.Column(db.Integer, db.ForeignKey("health_knowledge.id", ondelete="SET NULL"))
    content_version = db.Column(db.Integer)
    knowledge = db.relationship(HealthKnowledge)


class UserWellnessData(db.Model):
    __tablename__ = "user_wellness_data"
    __table_args__ = (db.Index("ix_wellness_subject_date", "UserID", "Date"),)
    id = db.Column(db.Integer, primary_key=True)
    UserID = db.Column(db.Integer, nullable=False)
    Date = db.Column(db.Date, nullable=False)
    Steps = db.Column(db.Integer)
    CaloriesBurned = db.Column(db.Integer)
    DistanceKm = db.Column(db.Numeric(12, 2))
    SleepHours = db.Column(db.Numeric(12, 2))
    HeartRate = db.Column(db.Integer)
    FoodItem = db.Column(db.String)
    CaloriesIntake = db.Column(db.Integer)
    Protein_g = db.Column(db.Numeric(12, 2))
    Fat_g = db.Column(db.Numeric(12, 2))
    Carbs_g = db.Column(db.Numeric(12, 2))
    WaterIntake_L = db.Column(db.Numeric(12, 2))
    Mood = db.Column(db.String)
    Recommendation = db.Column(db.Text)


class ChatFeedback(db.Model):
    __table_args__ = (db.CheckConstraint("rating IN ('good', 'bad')", name="ck_feedback_rating"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    user = db.relationship(User)
    interaction_id = db.Column(db.String(36), db.ForeignKey("chat_event.interaction_id"), unique=True, index=True)
    interaction = db.relationship(ChatEvent)
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=False)
    rating = db.Column(db.String(10), nullable=False)
    comment = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class KnowledgeChange(db.Model):
    __table_args__ = (db.UniqueConstraint("record_key", "version", name="uq_record_version"),)
    id = db.Column(db.Integer, primary_key=True)
    record_key = db.Column(db.String(64), nullable=False)
    version = db.Column(db.Integer, nullable=False)
    action = db.Column(db.String(20), nullable=False)
    actor_key = db.Column(db.String(64))
    snapshot = db.Column(db.JSON, nullable=False)
    created = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class Conversation(db.Model):
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    created = db.Column(db.DateTime, nullable=False)
    expires = db.Column(db.DateTime, nullable=False, index=True)


class SavedTurn(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.String(36), db.ForeignKey("conversation.id", ondelete="CASCADE"),
                                nullable=False, index=True)
    created = db.Column(db.DateTime, nullable=False)
    question = db.Column(db.Text, nullable=False)
    replies = db.Column(db.JSON, nullable=False)
    record_key = db.Column(db.String(64))
    version = db.Column(db.Integer)


class TopicCount(db.Model):
    day = db.Column(db.Date, primary_key=True)
    topic = db.Column(db.String(100), primary_key=True)
    requests = db.Column(db.Integer, nullable=False)

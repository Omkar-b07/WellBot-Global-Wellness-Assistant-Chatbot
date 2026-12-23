import csv
import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import inspect, text

from conftest import command
from models import ChatFeedback, HealthKnowledge, User, UserWellnessData, db

BASE = Path(__file__).resolve().parents[1]
TIP_HEADER = "intent,entity,response_en,response_hi\n"
TIP = "ask_wellness_tip,sleep,Example,उदाहरण\n"
OBSERVATION = ["42", "2025-05-10", "100", "10", "1.25", "7.5", "75", "sample", "50",
               "2.1", "1.1", "3.0", "1.2", "sample", "sample"]


def legacy(path, *, conflict=False):
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            CREATE TABLE health_knowledge(intent TEXT, entity TEXT, response_en TEXT, response_hi TEXT);
            CREATE TABLE user(id INTEGER PRIMARY KEY, email TEXT, password_hash VARCHAR(128),
                              preferred_language TEXT, age_group TEXT, is_admin BOOLEAN);
            CREATE TABLE chat_feedback(id INTEGER PRIMARY KEY, user_id VARCHAR(36), user_message TEXT,
                         bot_response TEXT, rating TEXT, comment TEXT, timestamp DATETIME);
            INSERT INTO user VALUES(5,'fixture@example.invalid','unused','hi',NULL,1);
            INSERT INTO chat_feedback VALUES(7,'5','fixture','sample','good',NULL,'2025-05-10 12:00:00');
            INSERT INTO health_knowledge VALUES('ask_wellness_tip','sleep','Example','उदाहरण');
        """)
        if conflict:
            conn.execute("INSERT INTO health_knowledge SELECT * FROM health_knowledge")
        fields = [c.name for c in UserWellnessData.__table__.c if c.name != "id"]
        defs = ", ".join(f'"{field}" TEXT' for field in fields)
        conn.execute(f"CREATE TABLE user_wellness_data ({defs})")
        # Two identical observations and one different observation on the same date.
        conn.executemany("INSERT INTO user_wellness_data VALUES (" + ",".join("?" * len(fields)) + ")",
                         [OBSERVATION, OBSERVATION, OBSERVATION[:2] + ["200"] + OBSERVATION[3:]])


def test_migration_preserves_keys_repeated_observations_and_relationships(make_app, tmp_path):
    legacy(tmp_path / "legacy.db")
    app = make_app("legacy.db")
    for _ in range(2):
        command(app, "db", "upgrade")
    command(app, "db", "check")
    with app.app_context():
        assert User.query.one().is_admin
        assert ChatFeedback.query.one().user_id == 5
        assert ChatFeedback.query.one().user.id == 5
        assert db.session.scalar(text("PRAGMA foreign_keys")) == 1
        assert not db.session.execute(text("PRAGMA foreign_key_check")).all()
        assert inspect(db.engine).get_pk_constraint("health_knowledge")["constrained_columns"] == ["id"]
        assert HealthKnowledge.query.one().response_hi == "उदाहरण"
        observations = UserWellnessData.query.all()
        assert len({r.id for r in observations}) == 3
        assert sorted(r.Steps for r in observations) == [100, 100, 200]
        assert all(r.Date == date(2025, 5, 10) and r.UserID == 42 and
                   r.DistanceKm == Decimal("1.25") for r in observations)
        assert db.session.scalar(text("SELECT count(*) FROM archive_v1_user_wellness_data")) == 3


def test_failed_migration_rolls_back_ddl_and_rows(make_app, tmp_path, caplog):
    path = tmp_path / "conflict.db"
    legacy(path, conflict=True)
    app = make_app("conflict.db")
    result = app.test_cli_runner().invoke(args=["db", "upgrade"])
    assert result.exit_code != 0
    assert "conflicting records" in caplog.text
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT count(*) FROM health_knowledge").fetchone()[0] == 2
        assert conn.execute("SELECT count(*) FROM user_wellness_data").fetchone()[0] == 3
        assert not conn.execute("SELECT name FROM sqlite_master WHERE name LIKE 'archive_v1_%'").fetchall()
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_configured_database_knowledge_import_and_repeated_seed(app, make_app):
    other = make_app("another.db")
    command(other, "db", "upgrade")
    assert "Inserted 8 " in command(app, "seed-knowledge")
    assert "Inserted 0 " in command(app, "seed-knowledge")
    with app.app_context():
        with (BASE / "health_knowledge.csv").open(encoding="utf-8-sig", newline="") as stream:
            original = {tuple(row.values()) for row in csv.DictReader(stream)}
        assert len(original) == 8
        assert original == {(r.intent, r.entity, r.response_en, r.response_hi)
                            for r in HealthKnowledge.query.all()}
        HealthKnowledge.query.first().response_en = "Reviewed"
        db.session.commit()
    command(app, "seed-knowledge")
    with app.app_context():
        assert HealthKnowledge.query.filter_by(response_en="Reviewed").count() == 1
    with other.app_context():
        assert HealthKnowledge.query.count() == 0


def test_knowledge_normalization_and_conflicting_import(app, tmp_path):
    file = tmp_path / "knowledge.csv"
    file.write_text(TIP_HEADER + TIP + TIP.replace("sleep", " Sleep "), encoding="utf8")
    assert "Inserted 1 " in command(app, "seed-knowledge", "--file", str(file))
    file.write_text(TIP_HEADER + TIP.replace("sleep", "stress") * 2 +
                    TIP.replace("sleep", "stress").replace("Example", "Conflict"), encoding="utf8")
    result = app.test_cli_runner().invoke(args=["seed-knowledge", "--file", str(file)])
    assert result.exit_code != 0
    with app.app_context():
        assert HealthKnowledge.query.one().entity == "sleep"


def test_repeat_wellness_import_preserves_multiplicity(app, tmp_path):
    file = tmp_path / "sample.csv"
    with file.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([c.name for c in UserWellnessData.__table__.c if c.name != "id"])
        writer.writerows([OBSERVATION, OBSERVATION, OBSERVATION[:2] + ["200"] + OBSERVATION[3:]])
    assert "Inserted 3 " in command(app, "import-wellness", "--file", str(file))
    assert "Inserted 0 " in command(app, "import-wellness", "--file", str(file))
    with app.app_context():
        assert sorted(o.Steps for o in UserWellnessData.query.all()) == [100, 100, 200]


def test_wellness_import_rolls_back_completed_batches(app, tmp_path):
    file = tmp_path / "invalid.csv"
    with file.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([c.name for c in UserWellnessData.__table__.c if c.name != "id"])
        writer.writerows([OBSERVATION] * 1000 + [["invalid"] + OBSERVATION[1:]])
    result = app.test_cli_runner().invoke(args=["import-wellness", "--file", str(file)])
    assert result.exit_code != 0
    with app.app_context():
        assert UserWellnessData.query.count() == 0

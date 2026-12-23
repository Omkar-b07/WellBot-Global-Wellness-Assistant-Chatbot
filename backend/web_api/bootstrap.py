"""One-shot, local Compose initialization. Stop on a nonempty outdated schema."""
from pathlib import Path
import os
import secrets
import sqlite3

from alembic.config import Config
from alembic.script import ScriptDirectory
from flask_migrate import upgrade


def initialize():
    os.umask(0o077)
    for directory in ("/keys", "/data"):
        os.chmod(directory, 0o700)
    path = Path("/data/project.db")
    fresh = not path.exists() or path.stat().st_size == 0
    for name in ("SECRET_KEY", "JWT_SECRET_KEY"):
        key = Path("/keys") / name
        if not key.exists():
            if not fresh:
                raise SystemExit("Restore the matching key volume before opening this database.")
            with key.open("x") as stream:
                stream.write(secrets.token_hex(32))

    from app import app
    from imports import import_knowledge
    with app.app_context():
        if not fresh and os.getenv("WELLBOT_ALLOW_MIGRATION") != "1":
            config = Config()
            config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
            head = ScriptDirectory.from_config(config).get_current_head()
            with sqlite3.connect(path) as conn:
                if conn.execute("SELECT version_num FROM alembic_version").fetchall() != [(head,)]:
                    raise SystemExit("Back up and test the migration before explicitly upgrading.")
        upgrade()
        if fresh:
            import_knowledge(Path(__file__).parent / "health_knowledge.csv")
        os.chmod(path, 0o600)
        with sqlite3.connect(path) as conn:
            if conn.execute("PRAGMA quick_check").fetchall() != [("ok",)] or conn.execute(
                    "PRAGMA foreign_key_check").fetchone():
                raise SystemExit("Database checks failed.")


if __name__ == "__main__":
    initialize()

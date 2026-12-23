"""Bound expensive password checks across workers without keeping addresses or emails."""
from contextlib import closing
import hmac
from pathlib import Path
import sqlite3
import tempfile
import time

from flask import current_app, jsonify, request
from werkzeug.exceptions import TooManyRequests, ServiceUnavailable


WINDOW = 300


def limit(identity, scope):
    app = current_app
    secret = app.secret_key
    key = secret.encode() if isinstance(secret, str) else secret

    def token(value):
        return hmac.digest(key, value.encode("utf-8", errors="replace"), "sha256").hex()

    now = int(time.time())
    bucket = now // WINDOW
    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    parent = Path(uri[10:]).parent if app.testing else Path(tempfile.gettempdir())
    folder = parent / ("wellbot-" + token("limits:" + uri)[:24])
    try:
        folder.mkdir(mode=0o700, exist_ok=True)
        with closing(sqlite3.connect(folder / "limits.db", timeout=2)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("CREATE TABLE IF NOT EXISTS attempts (key TEXT PRIMARY KEY, epoch INTEGER, n INTEGER)")
            conn.execute("DELETE FROM attempts WHERE epoch < ?", (bucket,))
            for label, cap in (("address:" + (request.remote_addr or "unknown"), 100),
                               (scope + ":" + identity, 10)):
                digest = token(f"{bucket}:{label}")
                row = conn.execute("SELECT n FROM attempts WHERE key=?", (digest,)).fetchone()
                if row and row[0] >= cap:
                    raise TooManyRequests(retry_after=WINDOW - now % WINDOW)
                conn.execute("INSERT INTO attempts VALUES (?,?,1) ON CONFLICT(key) "
                             "DO UPDATE SET n=n+1", (digest, bucket))
    except (sqlite3.Error, OSError):
        raise ServiceUnavailable() from None


def register_limits(app):
    @app.errorhandler(TooManyRequests)
    def limited(exc):
        return jsonify(msg="Too many attempts. Please wait and retry."), 429, {
            "Retry-After": str(exc.retry_after)
        }

    @app.errorhandler(ServiceUnavailable)
    def unavailable(_):
        return jsonify(msg="Authentication temporarily unavailable."), 503

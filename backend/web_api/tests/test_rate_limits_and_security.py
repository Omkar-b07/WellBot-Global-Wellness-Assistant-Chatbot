"""Exercise deployment controls with temporary SQLite files and synthetic accounts."""
from datetime import timedelta

import pytest

from conftest import post_session, register_and_login
from demo import app as demo
import throttle


def test_shared_login_window_and_reset(app, client, account, monkeypatch):
    monkeypatch.setattr(throttle.time, "time", lambda: 1800000020)
    for i in range(10):
        path = "/login" if i % 2 else "/admin/login"
        assert post_session(app.test_client(), path, account).status_code == 401
    blocked = post_session(client, "/login", dict(account, email=account["email"].upper()))
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) == 280
    monkeypatch.setattr(throttle.time, "time", lambda: 1800000301)
    assert post_session(client, "/login", account).status_code == 401


def test_aggregate_limit_does_not_trust_forwarded_headers(app, client, monkeypatch):
    monkeypatch.setattr(throttle.time, "time", lambda: 1800000020)
    with app.test_request_context("/", environ_base={"REMOTE_ADDR":"127.0.0.1"}, headers={"X-Forwarded-For": "192.0.2.4"}):
        for number in range(100):
            throttle.limit(str(number), "registration")
    blocked = post_session(client, "/login", dict(email="new@example.invalid", password="synthetic"))
    assert blocked.status_code == 429


def test_limits_do_not_record_credentials_or_message(app, client, account, tmp_path):
    register_and_login(client, account)
    path, = tmp_path.glob("wellbot-*/limits.db")
    assert all(item.encode() not in path.read_bytes() for item in [account["email"], account["password"], "127.0.0.1"])


def test_expiry_and_headers(app, client):
    assert app.config["JWT_ACCESS_TOKEN_EXPIRES"] == timedelta(minutes=15)
    assert app.permanent_session_lifetime == timedelta(minutes=30)
    assert not app.config["SESSION_REFRESH_EACH_REQUEST"]
    assert client.get("/health").headers["X-Content-Type-Options"] == "nosniff"


def test_production_rejects_reused_secrets(make_app, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    for key in ("SECRET_KEY", "JWT_SECRET_KEY"):
        monkeypatch.setenv(key, "a"*45)
    with pytest.raises(RuntimeError, match="distinct secrets"):
        make_app(SECRET_KEY="a"*45, JWT_SECRET_KEY="a"*45)


def test_demo_has_no_account_analytics_or_chat_handlers():
    client = demo.test_client()
    assert client.get("/health").json == {"status": "ok"}
    assert "connect-src 'none'" in client.get("/health").headers["Content-Security-Policy"]
    for url in ("/chat", "/feedback", "/register", "/login", "/admin/login", "/api/account/export"):
        assert client.post(url, json={}).status_code == 404
    for url in ("/api/history", "/profile", "/api/admin/dashboard_data", "/api/csrf"):
        assert client.get(url).status_code == 404

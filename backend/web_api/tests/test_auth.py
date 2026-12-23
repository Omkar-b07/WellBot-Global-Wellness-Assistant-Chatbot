from unittest.mock import Mock

import pytest
import requests
from werkzeug.security import check_password_hash

from conftest import (
    command, make_admin, post_session, register_and_login, session_headers,
)
from models import ChatFeedback, User, db

TIP = {"intent": "ask_wellness_tip", "entity": " Sleep ", "response_en": "Example", "response_hi": "उदाहरण"}


def test_first_and_later_registration_are_normal(app, client, account):
    for email in ("Student@Example.Invalid", "second@example.invalid"):
        assert post_session(client, "/register", {**account, "email": email, "is_admin": True}).status_code == 201
    with app.app_context():
        users = User.query.order_by(User.id).all()
        assert len(users) == 2 and not any(u.is_admin for u in users)
        assert users[0].email == account["email"]
        assert users[0].password_hash != account["password"]
        assert check_password_hash(users[0].password_hash, account["password"])
    assert post_session(client, "/admin/login", account).status_code == 401
    assert client.get("/api/admin/dashboard_data").status_code == 401
    assert post_session(client, "/admin/add_tip", TIP).status_code == 401


def test_duplicate_email_is_normalized(app, client, account):
    assert post_session(client, "/register", account).status_code == 201
    duplicate = dict(account, email="  STUDENT@example.invalid ")
    assert post_session(client, "/register", duplicate).status_code == 409
    with app.app_context():
        assert User.query.count() == 1


@pytest.mark.parametrize("bad", [
    {"password": "short"}, {"password": " " * 10}, {"password": 42}, {"email": "invalid"},
    {"preferred_language": "xx"}, {"age_group": []}, {"age_group": "unknown"},
])
def test_invalid_registration(client, account, bad):
    assert post_session(client, "/register", {**account, **bad}).status_code == 400


def test_json_errors_and_expired_session_use_json(client, account):
    for path in ("/register", "/login", "/admin/login"):
        assert post_session(client, path, []).status_code == 400
        assert client.post(path, json=account).status_code == 400
    assert post_session(client, "/login", account).status_code == 401
    for path in ("/profile", "/api/admin/dashboard_data"):
        response = client.get(path, headers={"Accept": "*/*"})
        assert response.status_code == 401 and response.is_json
    assert client.get("/chat_page").status_code == 302


def test_profile_ownership_validation_and_logout(client, account):
    headers = register_and_login(client, account)
    assert client.get("/profile").json["email"] == account["email"]
    assert post_session(client, "/login", {**account, "password": "wrong"}).status_code == 401
    for invalid in ({"preferred_language": "es"}, {"age_group": 20}, {"is_admin": True}, {}):
        assert client.put("/profile", json=invalid, headers=headers).status_code == 400
    valid = {"preferred_language": "hi", "age_group": "18-24"}
    assert client.put("/profile", json=valid, headers=headers).status_code == 200
    assert client.get("/profile").json == {**valid, "email": account["email"], "preview": True}
    assert client.post("/logout", headers=headers).status_code == 200
    assert client.get("/profile").status_code == 401


@pytest.mark.parametrize("path,method", [("/chat", "POST"), ("/feedback", "POST"),
                                         ("/profile", "PUT"), ("/logout", "POST")])
def test_jwt_writes_reject_missing_and_incorrect_csrf(client, account, path, method):
    register_and_login(client, account)
    for headers in ({}, {"X-CSRF-TOKEN": "incorrect"}):
        response = client.open(path, method=method, json={}, headers=headers)
        assert response.status_code == 401 and response.is_json
    assert client.get("/profile").status_code == 200


def test_secure_browser_chat_and_feedback(make_app, account, monkeypatch, caplog):
    app = make_app(JWT_COOKIE_SECURE=True, SESSION_COOKIE_SECURE=True)
    command(app, "db", "upgrade")
    client = app.test_client()
    origin = "https://localhost"
    headers = register_and_login(client, dict(account, preferred_language="hi"), origin)
    assert client.get_cookie("access_token_cookie").http_only
    assert client.get_cookie("access_token_cookie").secure
    assert not client.get_cookie("csrf_access_token").http_only
    post = Mock()
    post.return_value.json.return_value = [{"text": "उदाहरण"}]
    monkeypatch.setattr(requests, "post", post)
    opts = dict(headers=headers, base_url=origin)
    assert client.post("/chat", json={"message": "   "}, **opts).status_code == 400
    response = client.post("/chat", json={"message": "synthetic-private-input"}, **opts)
    assert response.status_code == 200 and response.json["reply"] == "उदाहरण"
    assert post.call_args.kwargs["json"]["metadata"] == {"user_language": "hi"}
    data = dict(interaction_id=response.json["interaction_id"], user_message="synthetic-private-input", bot_response="उदाहरण", rating="good")
    assert client.post("/feedback", json=dict(data, rating="other"), **opts).status_code == 400
    assert client.post("/feedback", json=dict(data, user_id=999), **opts).status_code == 201
    with app.app_context():
        assert ChatFeedback.query.one().user.email == account["email"]
    assert "synthetic-private-input" not in caplog.text and account["email"] not in caplog.text


def test_admin_cli_access_and_revocation(app, client, account):
    assert "Administrator created" in make_admin(app, account)
    assert post_session(client, "/admin/login", account).status_code == 200
    assert client.get("/api/admin/dashboard_data").status_code == 200
    assert client.post("/admin/add_tip", json=TIP).status_code == 400
    tip = post_session(client, "/admin/add_tip", TIP)
    assert tip.status_code == 201
    assert post_session(client, "/admin/add_tip", dict(TIP, entity="sleep")).status_code == 409
    assert client.get("/api/admin/dashboard_data").json["total_tips"] == 1
    path = f"/admin/delete_tip/{tip.json['id']}"
    assert client.post(path, json={}).status_code == 400
    with app.app_context():
        User.query.one().is_admin = False
        db.session.commit()
    assert post_session(client, path, {}).status_code == 403
    assert client.get("/api/admin/dashboard_data").status_code == 401


def test_cli_never_promotes_existing_user(app, client, account):
    register_and_login(client, account)
    pw = account["password"]
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--email", account["email"]], input=f"{pw}\n{pw}\n"
    )
    assert result.exit_code != 0 and pw not in result.output
    assert post_session(client, "/admin/login", account).status_code == 401


def test_legacy_admin_forms_and_session_logout(make_app, account):
    app = make_app(LEGACY_UI=True)
    command(app, "db", "upgrade")
    client = app.test_client()
    make_admin(app, account)
    assert b'csrf_token' in client.get('/admin/login').data
    assert client.post("/admin/login", data=account, headers=session_headers(client)).status_code == 302
    assert client.post("/admin/add_tip", data=TIP, headers=session_headers(client)).status_code == 302
    page = client.get("/admin/dashboard")
    assert page.status_code == 200 and page.data.count(b'name="csrf_token"') == 3
    assert client.post("/admin/delete_tip/1", data={}, headers=session_headers(client)).status_code == 302
    assert client.get("/admin/logout").status_code == 405
    assert client.post("/admin/logout").status_code == 400
    assert client.post("/admin/logout", headers=session_headers(client)).status_code == 302
    assert client.get("/api/admin/dashboard_data").status_code == 401

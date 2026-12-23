"""Account privacy, history and independent review checks. Every test has a migrated temporary SQLite database."""
from datetime import datetime, timedelta
import hashlib
import hmac
import secrets

import pytest

from conftest import command, make_admin, post_session, register_and_login, jwt_headers
from models import (ChatEvent, ChatFeedback, Conversation, HealthKnowledge,
                    KnowledgeChange, SavedTurn, TopicCount, User, db)
from rasa_client import Reply

HISTORY = "/api/history"
DASHBOARD = "/api/admin/dashboard_data"
TEXT = "synthetic-private-canary"
SOURCE = dict(source_title="Synthetic reference", source_url="https://example.invalid/test")
DRAFT = dict(entity="test", intent="ask_symptom", response_en="Test only", response_hi="नमूना", **SOURCE)
DECISION = dict(action="approve", confirmed=True, reviewed_at="2020-02-02")


def identity(name):
    return dict(email=name+"@example.invalid", password=secrets.token_urlsafe(24))


def staff(app, name):
    user = identity(name)
    make_admin(app, user)
    browser = app.test_client()
    assert post_session(browser, "/admin/login", user).status_code == 200
    return browser


@pytest.fixture
def authorized(app, client, account, monkeypatch):
    app.config["PREVIEW"] = False
    monkeypatch.setattr("rasa_client.send", lambda *_: Reply(["Hello", "Sample"], "answered", "greet",
                                                           input_language="en"))
    return register_and_login(client, account)


def consent(client, days=7):
    return client.put(HISTORY, headers=jwt_headers(client), json=dict(days=days, consent=True))


def ask(client, **kwargs):
    return client.post("/chat", headers=jwt_headers(client), json=dict(message=TEXT, save=True, **kwargs))


def test_history_default_double_consent_and_csrf(client, authorized, app, caplog):
    assert client.get(HISTORY).json == dict(days=0, conversations=[])
    assert "conversation_id" not in ask(client).json
    assert client.put(HISTORY, json=dict(days=7, consent=True)).status_code == 401
    for data in (dict(days=7), dict(days=True, consent=True), dict(days=90, consent=True),
                 dict(days=30, consent=1), dict(days=7, consent="true")):
        assert client.put(HISTORY, headers=authorized, json=data).status_code == 400
    assert consent(client).status_code == 200
    assert "conversation_id" not in client.post("/chat", headers=authorized, json=dict(message=TEXT)).json
    with app.app_context():
        assert not SavedTurn.query.count()
        assert ChatEvent.query.count() == 2
    assert TEXT not in caplog.text


def test_history_object_ownership_and_deletion(app, client, authorized):
    consent(client)
    identifier = ask(client).json["conversation_id"]
    url = HISTORY + "/" + identifier
    assert ask(client, conversation_id=identifier).json["conversation_id"] == identifier
    assert len(client.get(url).json["turns"]) == 2
    assert TEXT not in client.get(HISTORY).text
    other = app.test_client()
    headers = register_and_login(other, identity("other"))
    consent(other)
    assert other.get(url).status_code == 404
    assert other.delete(url, headers=headers).status_code == 404
    assert ask(other, conversation_id=identifier).status_code == 404
    assert other.delete(HISTORY, headers=headers).status_code == 200
    assert client.get(url).json["turns"][0]["messages"] == ["Hello", "Sample"]
    assert client.delete(url).status_code == 401
    assert client.delete(url, headers=authorized).status_code == 200
    assert client.get(url).status_code == 404
    with app.app_context():
        assert not SavedTurn.query.count()


def test_history_expiry_no_extension_and_purge(app, client, authorized):
    consent(client, 30)
    identifier = ask(client).json["conversation_id"]
    shortened = consent(client, 7).json["conversations"][0]
    assert shortened == consent(client, 30).json["conversations"][0]
    assert datetime.fromisoformat(shortened["expires"]) - datetime.fromisoformat(shortened["created"]) == timedelta(days=7)
    with app.app_context():
        db.session.get(Conversation, identifier).expires = datetime(2000, 1, 1)
        db.session.commit()
    assert client.get(HISTORY+"/"+identifier).status_code == 404
    assert ask(client, conversation_id=identifier).status_code == 404
    assert "Removed 1" in command(app, "purge-history")
    assert client.get(HISTORY).json["conversations"] == []
    ask(client)
    assert consent(client, 0).json == dict(days=0, conversations=[])
    with app.app_context():
        assert not SavedTurn.query.count() and not Conversation.query.count()
        assert ChatEvent.query.count() == 2


def test_personal_export_and_account_erasure(client, app, account, authorized):
    consent(client)
    first = ask(client).json
    assert client.post("/feedback", headers=authorized,
                       json=dict(rating="good", interaction_id=first["interaction_id"])).status_code == 201
    old = app.test_client()
    post_session(old, "/login", account)
    path = "/api/account/export"
    body = dict(password=account["password"])
    assert client.post(path, json=body).status_code == 401
    assert client.post(path, headers=authorized, json=dict(password="invalid")).status_code == 400
    export = client.post(path, headers=authorized, json=body)
    assert export.status_code == 200 and "no-store" in export.cache_control
    assert all(k not in export.text for k in ("owner_ref", "password", "session_key", "account_key"))
    assert export.json["conversations"][0]["turns"][0]["question"] == TEXT
    assert export.json["feedback"][0]["rating"] == "good" and len(export.json["interactions"]) == 1
    url = "/api/account"
    assert client.delete(url, headers=authorized, json=body).status_code == 400
    assert client.delete(url, headers=authorized, json=dict(confirmation="DELETE",password="invalid")).status_code == 400
    body["confirmation"] = "DELETE"
    assert client.delete(url, json=body).status_code == 401
    assert client.delete(url, headers=authorized, json=body).status_code == 200
    with app.app_context():
        assert all(model.query.count() == 0 for model in (SavedTurn, Conversation, ChatFeedback, ChatEvent, User))
    register_and_login(client, account)
    assert old.get("/profile").status_code == 401


def test_password_rotates_all_sessions(app, client, authorized, account):
    other = app.test_client()
    post_session(other, "/login", account)
    url = "/api/account/password"
    body = dict(password=account["password"], new_password=secrets.token_urlsafe(24))
    assert client.post(url, json=body).status_code == 401
    for invalid in (dict(password="invalid"), dict(new_password="short"), dict(new_password=body["password"])):
        assert client.post(url, headers=authorized, json=body | invalid).status_code == 400
    assert client.post(url, headers=authorized, json=body).status_code == 200
    assert client.get("/profile").status_code == other.get("/profile").status_code == 401
    assert post_session(client, "/login", account).status_code == 401
    assert post_session(client, "/login", dict(account, password=body["new_password"])).status_code == 200


def test_reviewed_version_reverts_and_saved_answer_is_withdrawn(app, client, authorized, monkeypatch):
    editor, reviewer = staff(app, "editor"), staff(app, "reviewer")
    assert post_session(editor, "/admin/add_tip", dict(DRAFT, review_status="reviewed")).status_code == 400
    key = post_session(editor, "/admin/add_tip", DRAFT).json["id"]
    url = f"/api/admin/knowledge/{key}"
    assert client.get(url).status_code == 401
    assert editor.get(url).json["review_status"] == "unreviewed"
    assert post_session(reviewer, url, dict(DECISION, content_version=1)).status_code == 409
    submit = dict(DRAFT, action="submit", content_version=1)
    assert editor.post(url, json=submit).status_code == 400
    assert post_session(editor, url, dict(submit, source_url="")).status_code == 400
    assert post_session(editor, url, submit).json["review_status"] == "pending"
    assert post_session(editor, url, submit).status_code == 409
    approve = dict(DECISION, content_version=2)
    assert post_session(editor, url, approve).status_code == 403
    assert post_session(reviewer, url, dict(approve, confirmed=False)).status_code == 400
    assert post_session(reviewer, url, dict(approve, reviewed_at="2999-01-01")).status_code == 400
    assert post_session(reviewer, url, approve).json["review_status"] == "reviewed"
    info = editor.get(url).json
    assert info["reviewer"] == "reviewer@example.invalid" and info["editor"] == "editor@example.invalid"
    assert [h["action"] for h in info["history"]] == ["approve", "submit", "created"]
    monkeypatch.setattr("rasa_client.send",lambda *_: Reply(["Test only"],"answered","ask_symptom",key,"rasa","hi"))
    consent(client)
    saved = HISTORY+"/"+ask(client).json["conversation_id"]
    assert client.get(saved).json["turns"][0]["knowledge"]["content_version"] == 3
    assert editor.get(DASHBOARD).json["top_topics"] == []
    ask(client)
    ask(client)
    assert editor.get(DASHBOARD).json["top_topics"] == [dict(requests=3,topic="test")]
    with app.app_context():
        assert ChatEvent.query.first().knowledge_id is None
        assert not SavedTurn.query.first().replies
    changed = post_session(editor, url, dict(submit, action="save", response_hi="दूसरा नमूना", content_version=3))
    assert changed.json["review_status"] == "pending" and changed.json["reviewed_at"] is None
    assert "Test only" not in client.get(saved).text
    assert ask(client).status_code == 502
    assert post_session(reviewer, url, dict(action="reject", confirmed=True, content_version=4)).json["review_status"] == "rejected"
    with app.app_context():
        assert KnowledgeChange.query.count() == 5
        assert TopicCount.query.one().requests == 3


def test_rejection_cannot_be_self_approved_by_resubmission(app):
    first, other = staff(app, "one"), staff(app, "two")
    key = post_session(first, "/admin/add_tip", DRAFT).json["id"]
    url = f"/api/admin/knowledge/{key}"
    assert post_session(first,url,dict(DRAFT, action="submit",content_version=1)).status_code == 200
    assert post_session(other,url,dict(action="reject",confirmed=True,content_version=2)).status_code == 200
    assert post_session(other,url,dict(DRAFT, action="submit",content_version=3)).status_code == 200
    for actor in (first, other):
        assert not actor.get(url).json["can_review"]
        assert post_session(actor,url,dict(DECISION,content_version=4)).status_code == 403


def test_dashboard_dates_and_separate_frozen_report(app, client, authorized):
    command(app, "seed-knowledge")
    admin = staff(app, "analyst")
    ask(client)
    with app.app_context():
        assert HealthKnowledge.query.filter_by(review_status="unreviewed").count() == 8
        assert KnowledgeChange.query.count() == 0
        ChatEvent.query.one().timestamp = datetime(2026, 1, 1, 23, 59, 59)
        db.session.commit()
    assert admin.get(DASHBOARD+"?from=2026-02-01&to=2026-01-01").status_code == 400
    day = admin.get(DASHBOARD+"?from=2026-01-01&to=2026-01-01").json
    assert day["total_chats"] == 1 and day["weekly"] == {"2025-12-29":1}
    empty = admin.get(DASHBOARD+"?from=2026-01-02").json
    assert empty["total_chats"] == 0 and not empty["daily"] and not empty["weekly"]
    assert day["evaluation"] == empty["evaluation"]
    assert day["evaluation"] is None  # Public test tree excludes the private benchmark records.


def test_migration_preserves_legacy_owner(make_app):
    app = make_app()
    command(app,"db","upgrade","0003_retrieval")
    with app.app_context():
        db.session.execute(db.text("INSERT INTO user(id,email,password_hash,preferred_language,is_admin) "
                                   "VALUES(42,'fixture@example.invalid','disabled','en',0)"))
        db.session.commit()
    command(app,"db","upgrade")
    with app.app_context():
        key = hmac.new(app.config["SECRET_KEY"].encode(), b"owner:42", hashlib.sha256).hexdigest()
        assert User.query.one().account_key == key and User.query.one().history_days == 0


def test_staff_account_cannot_be_removed_by_consumer_flow(app):
    account = identity("staff")
    make_admin(app, account)
    browser = app.test_client()
    post_session(browser, "/login", account)
    result = browser.delete("/api/account", json=dict(password=account["password"], confirmation="DELETE"),
                            headers=jwt_headers(browser))
    assert result.status_code == 409
    assert browser.get("/profile").status_code == 200


def test_new_draft_requires_submission_and_different_staff_member(app):
    editor = staff(app, "author")
    result = post_session(editor, "/admin/add_tip", dict(DRAFT, action="save"))
    record = editor.get(f"/api/admin/knowledge/{result.json['id']}").json
    assert record["review_status"] == "draft" and not record["can_review"]
    assert record["reviewed_at"] is None and record["reviewer"] is None

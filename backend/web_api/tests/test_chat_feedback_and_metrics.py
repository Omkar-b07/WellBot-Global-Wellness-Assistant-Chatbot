"""Chat transport, feedback and analytics checks on disposable SQLite."""
from datetime import datetime
from unittest.mock import Mock
from uuid import UUID

import pytest
import requests
from sqlalchemy import text

from conftest import command, make_admin, post_session, register_and_login
from models import ChatEvent, ChatFeedback, HealthKnowledge, db
from rasa_client import ChatError, parse_reply, send

TIP = dict(intent="ask_wellness_tip", entity="sleep", response_en="Sample", response_hi="उदाहरण")
META = dict(kind="knowledge", intent="ask_wellness_tip", knowledge_id=1)
ANSWER = [{"text": "Sample"}, {"custom": {"wellbot": META}}]


def admin_client(app, account):
    admin = dict(account, email="staff@example.invalid")
    make_admin(app, admin)
    client = app.test_client()
    assert post_session(client, "/admin/login", admin).status_code == 200
    return client


def simulate(monkeypatch, *replies):
    responses = []
    for body in replies:
        if isinstance(body, Exception):
            responses.append(body)
        else:
            response = Mock(status_code=200)
            response.json.return_value = body
            responses.append(response)
    post = Mock(side_effect=responses)
    monkeypatch.setattr(requests, "post", post)
    return post


@pytest.mark.parametrize("payload", [
    [], {}, None, [None], [{"text": " "}], [{"image": 2}], [{"text": 5}],
    [{"text": "sample"}, {"bad": "entry"}], [{"custom": {"wellbot": META}}],
    [{"text": "sample", "custom": {"wellbot": {"kind": "bogus"}}}],
    [{"text": "sample", "custom": {"wellbot": dict(META, knowledge_id=True)}}],
    [{"text": "sample", "custom": {"wellbot": dict(META, intent="raw user text")}}],
])
def test_invalid_responses_rejected(payload):
    with pytest.raises(ChatError) as error:
        parse_reply(payload)
    assert error.value.status == 502


@pytest.mark.parametrize("failure,code", [
    (requests.Timeout(), 504), (requests.ConnectionError(), 503), (requests.HTTPError(), 502),
    (ValueError(), 502), ([], 502), (ANSWER, 502),
    ([{"text": "Try again", "custom": {"wellbot": {"kind": "failure"}}}], 503),
])
def test_failed_request_still_counted_and_cannot_be_rated(app, client, account, monkeypatch, failure, code):
    headers = register_and_login(client, account)
    simulate(monkeypatch, failure)
    result = client.post("/chat", json={"message": "sample"}, headers=headers)
    assert result.status_code == code
    identifier = result.json["interaction_id"]
    assert UUID(identifier).version == 4
    with app.app_context():
        event = ChatEvent.query.one()
        assert event.interaction_id == identifier and event.outcome == "failed"
        assert event.latency_ms >= 0 and event.knowledge_id is None
    assert client.post("/feedback", json=dict(interaction_id=identifier, rating="good"), headers=headers).status_code == 404


def test_malformed_json(monkeypatch):
    response = Mock()
    response.json.side_effect = ValueError("sensitive detail")
    monkeypatch.setattr(requests, "post", Mock(return_value=response))
    with pytest.raises(ChatError) as exc:
        send("http://example.invalid", "id", "example", "en")
    assert exc.value.status == 502 and "sensitive" not in str(exc.value)


def test_ordered_reply_and_feedback_ownership(app, client, account, monkeypatch):
    headers = register_and_login(client, account)
    other = app.test_client()
    other_headers = register_and_login(other, dict(account, email="second@example.invalid"))
    post = simulate(monkeypatch, [{"text": "First"}, {"text": "Last"}])
    result = client.post("/chat", json={"message": "private question"}, headers=headers)
    assert result.json["messages"] == ["First", "Last"]
    assert result.json["reply"] == "First\nLast"
    rating = dict(interaction_id=result.json["interaction_id"], user_message="forged",
                  bot_response="forged", rating="good", user_id=2, knowledge_id=100)
    assert other.post("/feedback", json=rating, headers=other_headers).status_code == 404
    assert client.post("/feedback", json={"rating": "good"}, headers=headers).status_code == 400
    assert client.post("/feedback", json=rating, headers=headers).status_code == 201
    assert client.post("/feedback", json=dict(rating, rating="bad"), headers=headers).status_code == 409
    with app.app_context():
        row = ChatFeedback.query.one()
        assert row.rating == "good" and row.user.email == account["email"]
        assert row.user_message == row.bot_response == ""
        event = row.interaction
        assert event.knowledge_id is None and event.intent is None
        assert len(event.owner_ref) == 64 and event.owner_ref != post.call_args.kwargs["json"]["sender"]
        assert "private question" not in str(vars(event)) and "First" not in str(vars(event))


def test_three_chats_one_rating_and_daily_metrics(app, client, account, monkeypatch):
    headers = register_and_login(client, account)
    staff = admin_client(app, account)
    assert post_session(staff, "/admin/add_tip", TIP).status_code == 201
    assert staff.get("/api/admin/dashboard_data").json["satisfaction_rate"] is None
    unsupported = [{"text": "Unsupported", "custom": {"wellbot": dict(intent="out_of_scope", kind="unsupported")}}]
    simulate(monkeypatch, ANSWER, unsupported, requests.Timeout())
    first = client.post("/chat", json={"message": "synthetic"}, headers=headers)
    assert first.json["knowledge"] == dict(id=1, content_version=1, review_status="unreviewed",
                                          reviewed_at=None, source_title=None, source_url=None)
    rating = dict(interaction_id=first.json["interaction_id"], rating="bad")
    assert client.post("/feedback", json=rating, headers=headers).status_code == 201
    assert client.put("/profile", json=dict(preferred_language="hi"), headers=headers).status_code == 200
    assert client.post("/chat", json={"message": "example"}, headers=headers).status_code == 200
    assert client.post("/chat", json={"message": "example"}, headers=headers).status_code == 504
    with app.app_context():
        events = ChatEvent.query.all()
        assert len({e.interaction_id for e in events}) == 3
        for n, event in enumerate(events):
            event.timestamp = datetime(2025, 1, 1 + n // 2)
            event.latency_ms = 100 * (n + 1)
        db.session.commit()
    data = staff.get("/api/admin/dashboard_data").json
    assert data["total_chats"] == 3 and data["total_feedback"] == 1
    assert data["answered"] == data["unsupported"] == data["failed"] == 1
    assert data["clarification"] == data["satisfaction_rate"] == 0
    assert data["languages"] == {"en": 1, "hi": 2}
    assert data["average_response_ms"] == 200 and data["fallback_rate"] == 33.33
    assert data["chart_activity_data"] == [2, 1] and data["chart_feedback_data"]["data"] == [0, 1]
    assert data["top_topics"] == [{"topic": "sleep", "requests": 1}]
    assert data["poorly_rated"] == [dict(knowledge_id=1, intent=TIP["intent"], topic="sleep", version=1, bad=1)]
    assert data["feedback_logs"][0]["knowledge_id"] == 1
    assert "user_message" not in data["feedback_logs"][0]
    assert post_session(staff, "/admin/delete_tip/1", {}).status_code == 200
    with app.app_context():
        assert ChatFeedback.query.one().interaction.knowledge_id is None
        assert ChatEvent.query.count() == 3


def test_ready_is_separate_from_liveness(app, client, monkeypatch):
    ready = Mock(status_code=200)
    ready.json.return_value = {"status": "ok"}
    get = Mock(side_effect=[ready, ready, ready, ready, requests.Timeout(), ready])
    monkeypatch.setattr(requests, "get", get)
    assert client.get("/health").status_code == 200 and get.call_count == 0
    assert client.get("/ready").status_code == 503
    command(app, "seed-knowledge")
    assert client.get("/ready").status_code == 200
    assert client.get("/ready").json["checks"] == dict(rasa=False, actions=True, database=True)
    with app.app_context():
        assert ChatEvent.query.count() == 0


def test_source_changes_and_response_consistency(app, client, account, monkeypatch):
    staff = admin_client(app, account)
    assert post_session(staff, "/admin/add_tip", dict(TIP, source_url="javascript:alert(1)")).status_code == 400
    assert post_session(staff, "/admin/add_tip", TIP).status_code == 201
    url = "/admin/tips/1/source"
    assert post_session(staff, url, dict(review_status="reviewed")).status_code == 400
    fields = dict(review_status="reviewed", reviewed_at="2020-02-02",
                  source_title="Synthetic example", source_url="https://example.invalid/")
    assert post_session(staff, url, dict(fields, reviewed_at="2999-12-31")).status_code == 400
    assert staff.post(url, json=fields).status_code == 400
    headers = register_and_login(client, account)
    assert post_session(client, url, fields).status_code == 401
    assert post_session(staff, url, fields).status_code == 400
    route = "/api/admin/knowledge/1"
    edit = dict(TIP, action="submit", source_title=fields["source_title"],
                source_url=fields["source_url"], content_version=1)
    assert post_session(staff, route, edit).json["content_version"] == 2
    reviewer = dict(account, email="independent@example.invalid")
    make_admin(app, reviewer)
    independent = app.test_client()
    assert post_session(independent, "/admin/login", reviewer).status_code == 200
    approve = dict(action="approve", confirmed=True, reviewed_at=fields["reviewed_at"], content_version=2)
    assert post_session(staff, route, approve).status_code == 403
    assert post_session(independent, route, approve).json["content_version"] == 3
    assert post_session(staff, url, {}).status_code == 400
    assert post_session(staff, url, dict(review_status="unreviewed", content_version=1)).status_code == 409
    command(app, "seed-knowledge")
    simulate(monkeypatch, ANSWER, [{"text": "Wrong response"}, ANSWER[-1]])
    result = client.post("/chat", json={"message": "test"}, headers=headers)
    assert result.json["knowledge"] == dict(fields, id=1, content_version=3)
    assert client.post("/chat", json={"message": "test"}, headers=headers).status_code == 502


def test_legacy_feedback_preserved_without_inventing_traffic(make_app):
    app = make_app(LEGACY_UI=True)
    command(app, "db", "upgrade", "0001_preserve_legacy")
    with app.app_context(), db.engine.begin() as conn:
        conn.execute(text("INSERT INTO user VALUES (1,'old@example.invalid','unused','hi',NULL,0)"))
        conn.execute(text("INSERT INTO chat_feedback VALUES (2,1,'old','reply','good',NULL,'2025-01-01 12:00:00')"))
        conn.execute(text("INSERT INTO health_knowledge VALUES (3,'ask_symptom','flu','example','उदाहरण')"))
    command(app, "db", "upgrade")
    command(app, "db", "check")
    with app.app_context():
        rating = ChatFeedback.query.one()
        assert rating.user_message == "old" and rating.bot_response == "reply" and rating.interaction is None
        tip = HealthKnowledge.query.one()
        assert tip.id == 3 and tip.review_status == "unreviewed" and tip.source_url is None
        assert ChatEvent.query.count() == 0
    staff = admin_client(app, dict(password="fixture-only"))
    assert b"Legacy" in staff.get("/admin/dashboard").data
    data = staff.get("/api/admin/dashboard_data").json
    assert data["total_feedback"] == 1 and data["total_chats"] == 0

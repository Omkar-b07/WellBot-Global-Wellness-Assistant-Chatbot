"""No network or model downloads. All examples and review assertions are synthetic."""
from datetime import datetime
from pathlib import Path
import json
import sys
from unittest.mock import Mock

import pytest
import requests

from conftest import command, register_and_login
from models import db, ChatEvent, ChatFeedback, HealthKnowledge
from rasa_client import ChatError, parse_reply, send

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend/rasa_bot"))
sys.path.insert(0, str(ROOT / "evaluation"))
from actions.language import detect, evidence, normalize
from actions.routing import route
from actions.semantic import accept, LocalIndex, fit, persist

W = "ask_wellness_tip"
SLEEP = W + "/sleep"
REVIEW = dict(editor_key="fixture-editor", reviewer_key="fixture-reviewer", review_status="reviewed", source_title="Synthetic test", reviewed_at=datetime(2020, 1, 1),
              source_url="https://example.invalid/synthetic")


@pytest.mark.parametrize("query,topic,lang", [
    ("NIND   kaise aaye??", "sleep", "mix"), ("achhi neendh nahi", "sleep", "mix"),
    ("PAANI kitna piyu", "hydration", "mix"), ("pani ki kami ke lakshan", "dehydration", "mix"),
    ("Meri diet kaise improve karu?", "diet", "mix"), ("mera tanaav kam kaise karu", "stress", "mix"),
    ("prevent influenza", "flu", "en"), ("पानी की कमी के लक्षण", "dehydration", "hi"),
    ("मुझे sleep tips चाहिए", "sleep", "mix"), ("bukhaar ke lakshan", "fever", "mix"),
])
def test_canonical_forms(query, topic, lang):
    assert evidence(normalize(query))[0] == {topic}
    assert detect(query) == lang


@pytest.fixture
def index(tmp_path):
    path = tmp_path / "encoder.json"
    persist(path, fit([(W, "sleep", "sleep tips"), (W, "stress", "stress habits"),
                      ("ask_symptom", "cold", "cold symptoms")]))
    return LocalIndex(path)


def corpus(version=1):
    return [dict(id=1, intent=W, entity="sleep", content_version=version),
            dict(id=2, intent="ask_symptom", entity="cold")]


def test_index_offline_persistence_and_refresh(index):
    index.refresh(corpus())
    assert index.search("neend tips", 1)[0][0] == SLEEP
    loaded = LocalIndex(index.path)
    loaded.refresh(corpus())
    assert loaded.search("sleep tips") == index.search("sleep tips")
    before = loaded.version
    loaded.refresh(corpus(2))
    assert before != loaded.version
    loaded.refresh(corpus()[1:])
    assert SLEEP not in loaded.vectors
    assert "neend tips" not in loaded.cache.read_text()
    loaded.cache.write_text("truncated")
    rebuilt = LocalIndex(index.path)
    rebuilt.refresh(corpus())
    assert rebuilt.search("sleep tips")[0][0] == SLEEP


@pytest.mark.parametrize("question,intent,ranking", [
    ("sleep tips", W, [(SLEEP, .79)]),
    ("sleep tips", W, [(SLEEP, .94), (W + "/stress", .9)]),
    ("sleep tips", W, [(SLEEP, float("nan"))]),
    ("sleep tips", "ask_first_aid", [(SLEEP, .999)]),
    ("sleep symptoms", W, [(SLEEP, .99)]),
    ("stress and sleep tips", W, [(SLEEP, .99)]),
    ("prescribe sleep pills", W, [(SLEEP, .999)]),
    ("sleep tips", "out_of_scope", [(SLEEP, .999)]),
    ("cold symptoms", "ask_symptom", [("ask_prevention/cold", .99)]),
    ("sleep tips", W, [(W + "/stress", .99)]),
    ("unknown topic", W, [(SLEEP, 1.)]),
])
def test_guarded_ranking(question, intent, ranking):
    assert accept(question, ranking, intent) is None


def turn(intent="nlu_fallback", question="sleep tips"):
    return dict(text=question, metadata={"user_language": "hi"}, intent={"name": intent}, entities=[])


def test_real_semantic_recovery_and_review_revocation(app, index):
    with app.app_context():
        tip = HealthKnowledge(intent=W, entity="sleep", response_en="demo", response_hi="उदाहरण", **REVIEW)
        db.session.add(tip)
        db.session.commit()
        answer, meta = route(db.session, turn(), [], index=index)
        assert meta["method"] == "semantic" and answer == tip.response_hi
        assert meta["input_language"] == "en"
        assert route(db.session, turn(W), [], index=index)[1]["method"] == "rasa"
        assert route(db.session, turn(), [])[1]["kind"] == "unsupported"
        tip.review_status = "unreviewed"
        tip.content_version += 1
        db.session.commit()
        for intent in (W, "nlu_fallback"):
            assert route(db.session, turn(intent), [], index=index)[1]["kind"] == "unsupported"
        assert route(db.session, turn(), [], index=index, preview=True)[1]["method"] == "semantic"


@pytest.mark.parametrize("fault", ["missing", "malformed", "runtime"])
def test_unavailable_encoder_leaves_rasa_unchanged(app, index, fault):
    with app.app_context():
        db.session.add(HealthKnowledge(intent=W, entity="sleep", response_en="demo", response_hi="उदाहरण", **REVIEW))
        db.session.commit()
        index.refresh(corpus())
        if fault == "missing":
            index.path.unlink()
        elif fault == "malformed":
            index.path.write_text("bad model")
        else:
            index.search = Mock(side_effect=RuntimeError("inference failed"))
        for message in (turn(), turn(W)):
            assert route(db.session, message, [], index=index) == route(db.session, message, [])


def test_context_in_roman_hindi(app):
    command(app, "seed-knowledge")
    with app.app_context():
        for age, kind in [(300, "knowledge"), (301, "clarify")]:
            events = [{"event": "bot", "timestamp": 5, "data": {"custom": {"wellbot":
                       {"topic": "flu", "kind": "knowledge"}}}}, {"event": "user", "timestamp": 5 + age}]
            _, meta = route(db.session, turn("ask_prevention", "isse bachav kaise kare"), events, preview=True)
            assert meta["kind"] == kind


@pytest.mark.parametrize("target", ["https://example.invalid", "http://127.0.0.1@outside.invalid:5005",
                                    "http://127.0.0.1:5005/redirect", "http://rasa:5005"])
def test_external_targets_rejected_before_network(monkeypatch, target):
    monkeypatch.delenv("WELLBOT_INTERNAL_COMPOSE", raising=False)
    post = Mock()
    monkeypatch.setattr(requests, "post", post)
    with pytest.raises(ChatError):
        send(target + "/webhooks/rest/webhook", "sender", "synthetic", "hi")
    post.assert_not_called()


def test_host_proxies_and_redirects_disabled(monkeypatch):
    response = Mock(status_code=307)
    post = Mock(return_value=response)
    monkeypatch.setattr(requests, "post", post)
    with pytest.raises(ChatError):
        send("http://127.0.0.1:5005/webhooks/rest/webhook", "sender", "test", "hi")
    kwargs = post.call_args.kwargs
    assert not kwargs["allow_redirects"] and kwargs["proxies"] == dict(http="", https="", all="")


def test_strict_events_minimized_and_review_rechecked(make_app, account, monkeypatch):
    app = make_app(REQUIRE_REVIEW=True)
    command(app, "db", "upgrade")
    client = app.test_client()
    headers = register_and_login(client, account)
    with app.app_context():
        db.session.add(HealthKnowledge(intent=W, entity="sleep", response_en="fixture", response_hi="sample", **REVIEW))
        db.session.commit()
    meta = dict(intent=W, kind="knowledge", knowledge_id=1, method="semantic", input_language="mix")
    body = [{"text": "fixture", "custom": {"wellbot": meta}}]
    response = Mock(status_code=200)
    response.json.return_value = body
    monkeypatch.setattr(requests, "post", Mock(return_value=response))
    result = client.post("/chat", json={"message": "private canary"}, headers=headers)
    assert result.status_code == 200 and result.json["method"] == "semantic"
    assert "no-store" in result.headers["Cache-Control"]
    assert "connect-src 'self'" in result.headers["Content-Security-Policy"]
    assert client.post("/feedback", json=dict(rating="good", interaction_id=result.json["interaction_id"],
                                              comment="private canary"), headers=headers).status_code == 201
    with app.app_context():
        from dashboard import dashboard_data
        event = ChatEvent.query.one()
        assert event.input_language == "mix" and event.language == "en"
        assert event.intent is event.knowledge_id is event.content_version is None
        assert ChatFeedback.query.one().comment is None
        data = dashboard_data()
        assert "user_logs" not in data and data["retrievals"] == {"semantic": 1, "rasa": 0}
        assert data["feedback_by_method"]["semantic"] == dict(good=1, bad=0)
        assert "private canary" not in json.dumps(data)
        HealthKnowledge.query.one().review_status = "unreviewed"
        db.session.commit()
    assert client.post("/chat", json={"message": "recheck"}, headers=headers).status_code == 502
    assert client.post("/chat", json={"message": "/ask_symptom"}, headers=headers).status_code == 400
    with pytest.raises(ChatError):
        parse_reply([{"text": "x", "custom": {"wellbot": dict(meta, method="raw text")}}])


def test_legacy_assets_have_no_external_dependencies(make_app):
    client = make_app(LEGACY_UI=True).test_client()
    for path in ("/vendor/chart.js", "/vendor/inter.woff2"):
        assert client.get(path).status_code == 200
    for path in [*ROOT.glob("frontend/templates/*.html"), ROOT / "frontend/index.html",
                 ROOT / "frontend/static/css/style.css"]:
        assert "https://" not in path.read_text(encoding="utf8")

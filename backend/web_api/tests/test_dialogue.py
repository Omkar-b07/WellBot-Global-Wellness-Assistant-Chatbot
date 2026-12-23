"""Exercise the pure dialogue functions without importing Rasa into Flask's venv."""
import sys
from pathlib import Path

import pytest

from conftest import command
from models import HealthKnowledge, db

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend/rasa_bot"))
sys.path.insert(0, str(ROOT / "evaluation"))
from actions.dialogue import SYSTEM, resolve
from validate import inspect


@pytest.fixture
def conn(app):
    command(app, "seed-knowledge")
    with app.app_context():
        yield db.session


def turn(conn, intent, message, *, lang="en", events=(), entity=None):
    entities = [] if entity is None else [{"entity": "condition", "value": entity}]
    return resolve(conn, {"intent": {"name": intent}, "text": message, "entities": entities,
                          "metadata": {"user_language": lang}}, events)


def history(meta, elapsed=2, extra=()):
    return [{"event": "bot", "timestamp": 10, "data": {"custom": {"wellbot": meta}}},
            *extra, {"event": "user", "timestamp": 10 + elapsed}]


@pytest.mark.parametrize("lang,query,intent,topic", [
    ("en", "influenza symptoms", "ask_symptom", "flu"),
    ("en", "prevention of diarahea", "ask_prevention", "diarrhea"),
    ("hi", "मधुमक्खी के डंक", "ask_first_aid", "bee sting"),
    ("hi", "मामूली जलने", "ask_first_aid", "minor burn"),
    ("hi", "नींद के सुझाव", "ask_wellness_tip", "sleep"),
])
def test_bilingual_canonical_answers(conn, lang, query, intent, topic):
    answer, meta = turn(conn, intent, query, lang=lang)
    row = HealthKnowledge.query.filter_by(intent=intent, entity=topic).one()
    assert answer == getattr(row, "response_" + lang)
    assert meta == dict(intent=intent, topic=topic, kind="knowledge", knowledge_id=row.id)


@pytest.mark.parametrize("age,expected", [(0, "knowledge"), (300, "knowledge"),
                                           (301, "clarify"), (-1, "clarify")])
def test_follow_up_expires(conn, age, expected):
    _, previous = turn(conn, "ask_symptom", "flu symptoms")
    _, meta = turn(conn, "ask_prevention", "How can I prevent it?", events=history(previous, age))
    assert meta["kind"] == expected
    if expected == "knowledge":
        assert meta["topic"] == "flu"
        assert db.session.get(HealthKnowledge, meta["knowledge_id"]).intent == "ask_prevention"


@pytest.mark.parametrize("barrier", ["restart", "session_started", "user", "bot"])
def test_senders_cannot_reach_past_intervening_events(conn, barrier):
    prior = history(dict(kind="knowledge", topic="flu"), extra=[{"event": barrier, "timestamp": 11}])
    _, meta = turn(conn, "ask_prevention", "इससे कैसे बचें", lang="hi", events=prior)
    assert meta["kind"] == "clarify" and "topic" not in meta


def test_current_topic_overrides_previous_and_ambiguous_questions_clarify(conn):
    _, prior = turn(conn, "ask_symptom", "flu symptoms")
    _, meta = turn(conn, "ask_prevention", "How can I prevent this cold?", events=history(prior))
    assert meta["topic"] == "cold"
    for query in ("flu and cold symptoms", "What symptoms should I watch for?"):
        _, meta = turn(conn, "ask_symptom", query, events=history(prior))
        assert meta["kind"] == "clarify" and "knowledge_id" not in meta


def test_pending_question_and_expiry(conn):
    _, pending = turn(conn, "ask_first_aid", "First aid please")
    assert pending["pending"] == "ask_first_aid"
    _, valid = turn(conn, "inform", "a cut", events=history(pending))
    assert valid["kind"] == "knowledge" and valid["topic"] == "cut"
    _, expired = turn(conn, "inform", "a cut", events=history(pending, 301))
    assert expired["kind"] == "clarify"


@pytest.mark.parametrize("intent,query,entity", [
    ("out_of_scope", "unknown request", None), ("nlu_fallback", "???", None),
    ("ask_symptom", "symptoms of unknown", "unknown"), ("ask_symptom", "sprain symptoms", "sprain"),
    ("ask_prevention", "yellow fever prevention", "fever"),
])
def test_unsupported_never_returns_old_topic_or_generic_default(conn, intent, query, entity):
    prior = history(dict(kind="knowledge", topic="flu"))
    for index, language in enumerate(("en", "hi")):
        answer, meta = turn(conn, intent, query, lang=language, events=prior, entity=entity)
        assert answer == SYSTEM["unsupported"][index]
        assert meta == {"kind": "unsupported", "intent": intent}


def test_validator_rejects_inconsistent_training_and_csv(tmp_path):
    data = tmp_path / "data"
    (data / "hi").mkdir(parents=True)
    (tmp_path / "domain.yml").write_text("intents:\n  - ask_symptom\n  - ask_prevention\nentities:\n")
    (data / "nlu.yml").write_text("""- intent: ask_symptom
  examples: |
    - [diarhea](condition)
    - [flu](severity)
    - [flu](severity)
    - [flu](wrong)
- intent: ask_prevention
  examples: |
    - [flu](condition)
- intent: unknown
  examples: |
    - Example
- lookup: condition
  examples: |
    - unsupported
""")
    (data / "hi/nlu.yml").write_text("""- synonym: diarrhea
  examples: |
    - फ्लू
- intent: ask_symptom
  examples: |
    - [फ्लू](condition)
""", encoding="utf8")
    csv_file = tmp_path / "broken.csv"
    csv_file.write_text("intent,entity,response_en,response_hi\nask_symptom,flu,,test\n"
                        "ask_symptom,Flu,test,\nask_symptom,diarrhea,test,test\n")
    pairs, issues = inspect(tmp_path, csv_file, {"flu": ["फ्लू"]})
    assert "ask_prevention/flu" in pairs["en"]["missing"]
    for finding in ("possible typo", "missing en", "missing hi", "duplicate key", "review synonym",
                    "repeated utterance", "unsupported intent", "topic tagged as severity",
                    "unsupported entity type", "unsupported lookup"):
        assert any(finding in issue for issue in issues), finding


def test_ambiguous_alias_definitions_are_rejected():
    _, issues = inspect(lexicon={"cold": ["सर्दी"], "flu": ["सर्दी"]})
    assert any("ambiguous reference alias" in problem for problem in issues)

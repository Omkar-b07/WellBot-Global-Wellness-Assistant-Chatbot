"""Shared read model for both admin interfaces. Daily counts use UTC event times."""
from datetime import date, datetime, time, timedelta
from pathlib import Path
import json
import re

from flask import has_request_context, request
from sqlalchemy import func
from sqlalchemy.orm import joinedload

from validation import ValidationError

from models import ChatEvent, ChatFeedback, HealthKnowledge, User, TopicCount, db


def citation(tip):
    return dict(id=tip.id, source_title=tip.source_title, source_url=tip.source_url,
                reviewed_at=tip.reviewed_at.date().isoformat() if tip.reviewed_at else None,
                review_status=tip.review_status, content_version=tip.content_version)


def evaluation():
    root = Path(__file__).resolve().parent.parent.parent
    try:
        path = root / "evaluation/phase3/results"
        scores = json.loads((path / "summary.json").read_text())
        report = (root / "docs/PHASE3.md").read_text(encoding="utf8")
        recorded = re.search(r"\*\*(\d+ \w+ \d{4}) · Local", report)[1]
        models = []
        for system, name in (("A", "wellbot-v2"), ("B", "wellbot-v3")):
            run = json.loads((path / f"{system}-test.json").read_text())
            models.append(dict(name=name, digest=run["model"], languages=[
                dict(language=key, n=scores[f"{system}-test-{key}"]["n"],
                     values=scores[f"{system}-test-{key}"]["values"])
                for key in ("en", "hi", "mix")]))
        return dict(date=recorded, models=models)
    except (OSError, ValueError, TypeError, KeyError):
        return None


def dashboard_data():
    args = request.args if has_request_context() else {}
    try:
        start, end = (date.fromisoformat(args[k]) if args.get(k) else None for k in ("from","to"))
        if start and end and end < start:
            raise ValueError
    except ValueError:
        raise ValidationError("Choose a valid date range.")
    def period(col, dates=False):
        filters = []
        if start:
            filters.append(col >= (start if dates else datetime.combine(start,time.min)))
        if end:
            filters.append(col <= (end if dates else datetime.combine(end,time.max)))
        return filters
    def events(*args):
        return db.session.query(*args).filter(*period(ChatEvent.timestamp))
    def feedback_query(*args):
        return db.session.query(*args).filter(*period(ChatFeedback.timestamp))

    count = func.count(ChatEvent.interaction_id)
    outcomes = dict(events(ChatEvent.outcome, count).group_by(ChatEvent.outcome).all())
    total = sum(outcomes.values())
    langs = dict(events(ChatEvent.language, count).group_by(ChatEvent.language).all())
    methods = dict(events(ChatEvent.method, count).group_by(ChatEvent.method).all())
    inputs = dict(events(ChatEvent.input_language, count).group_by(ChatEvent.input_language).all())
    by_method = {m: {"good": 0, "bad": 0} for m in ("rasa", "semantic", "other")}
    for method, rating, n in (db.session.query(ChatEvent.method, ChatFeedback.rating, func.count(ChatFeedback.id))
                              .select_from(ChatFeedback).filter(*period(ChatFeedback.timestamp)).outerjoin(ChatFeedback.interaction)
                              .group_by(ChatEvent.method, ChatFeedback.rating)):
        by_method[method or "other"][rating] += n
    mean = events(func.avg(ChatEvent.latency_ms)).scalar()
    day = func.date(ChatEvent.timestamp)
    daily = events(day, count).group_by(day).order_by(day).all()
    topics = (db.session.query(HealthKnowledge.entity, count)
              .join(ChatEvent, ChatEvent.knowledge_id == HealthKnowledge.id)
              .filter(*period(ChatEvent.timestamp)).group_by(HealthKnowledge.entity).order_by(count.desc(), HealthKnowledge.entity).limit(10))
    totals = dict(topics.all())
    for topic, n in (db.session.query(TopicCount.topic, func.sum(TopicCount.requests))
                     .filter(*period(TopicCount.day, True)).group_by(TopicCount.topic)):
        if n >= 3:
            totals[topic] = totals.get(topic, 0) + n
    topics = sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))[:10]
    weeks = {}
    for stamp, number in daily:
        value = date.fromisoformat(stamp)
        monday = (value - timedelta(days=value.weekday())).isoformat()
        weeks[monday] = weeks.get(monday, 0) + number
    negative = func.count(ChatFeedback.id)
    poorly_rated = (db.session.query(HealthKnowledge.id, HealthKnowledge.intent, HealthKnowledge.entity,
                                     ChatEvent.content_version, negative)
                    .select_from(ChatFeedback).join(ChatFeedback.interaction).join(ChatEvent.knowledge)
                    .filter(ChatFeedback.rating == "bad", *period(ChatFeedback.timestamp))
                    .group_by(HealthKnowledge.id, ChatEvent.content_version)
                    .order_by(negative.desc(), HealthKnowledge.id, ChatEvent.content_version).limit(10))
    ratings = dict(feedback_query(ChatFeedback.rating, negative).group_by(ChatFeedback.rating).all())
    good, bad = ratings.get("good", 0), ratings.get("bad", 0)
    tips = HealthKnowledge.query.order_by(HealthKnowledge.intent, HealthKnowledge.entity).all()
    intents = db.session.query(HealthKnowledge.intent, func.count()).group_by(HealthKnowledge.intent).all()
    logs = (ChatFeedback.query.filter(*period(ChatFeedback.timestamp)).options(joinedload(ChatFeedback.interaction).joinedload(ChatEvent.knowledge))
            .order_by(ChatFeedback.timestamp.desc(), ChatFeedback.id.desc()).limit(500))
    feedback = []
    for rating in logs:
        event = rating.interaction
        tip = event.knowledge if event else None
        feedback.append(dict(id=rating.id, interaction_id=rating.interaction_id, rating=rating.rating,
                             method=event.method if event else None, timestamp=str(rating.timestamp)[:10] if rating.timestamp else None,
                             topic=tip.entity if tip else None, knowledge_id=tip.id if tip else None,
                             intent=event.intent if event else None))
    unsupported = outcomes.get("unsupported", 0)
    return dict(
        model='wellbot-v3', evaluation=evaluation(), weekly=weeks, daily=dict(daily),
        retrievals={m: methods.get(m, 0) for m in ("rasa", "semantic")},
        input_languages={k: inputs.get(k, 0) for k in ("en", "hi", "mix")},
        feedback_by_method=by_method,
        total_users=User.query.count(), total_tips=len(tips), total_feedback=good + bad,
        satisfaction_rate=round(100 * good / (good + bad), 2) if good + bad else None,
        total_chats=total, answered=outcomes.get("answered", 0), failed=outcomes.get("failed", 0),
        unsupported=unsupported, clarification=outcomes.get("clarification", 0),
        fallback_rate=round(100 * unsupported / total, 2) if total else 0,
        average_response_ms=round(mean, 2) if mean is not None else None,
        languages={lang: langs.get(lang, 0) for lang in ("en", "hi")},
        top_topics=[dict(topic=topic, requests=n) for topic, n in topics],
        poorly_rated=[dict(knowledge_id=i, intent=intent, topic=topic, version=v, bad=n)
                      for i, intent, topic, v, n in poorly_rated],
        chart_feedback_data={"labels": ["Positive", "Negative"], "data": [good, bad]},
        chart_intent_labels=[i.replace("_", " ").title() for i, _ in intents],
        chart_intent_data=[n for _, n in intents],
        chart_activity_labels=[d for d, _ in daily] or ["No Data"],
        chart_activity_data=[n for _, n in daily] or [0],
        knowledge=[dict(**citation(t), intent=t.intent, entity=t.entity,
                        response_en=t.response_en, response_hi=t.response_hi) for t in tips],
        feedback_logs=feedback,
    )

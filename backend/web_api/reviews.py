"""Versioned editing and independent decisions for the bilingual library."""
from flask import g, jsonify, request
from sqlalchemy.exc import IntegrityError

from auth import admin_required, json_object
from dashboard import citation
from models import HealthKnowledge, KnowledgeChange, User, db
from validation import knowledge_values, source_fields, ValidationError


def snapshot(tip):
    return dict(**citation(tip), intent=tip.intent, entity=tip.entity,
                response_en=tip.response_en, response_hi=tip.response_hi)


def record(tip, action, actor):
    db.session.add(KnowledgeChange(record_key=tip.record_key, version=tip.content_version,
                                   action=action, actor_key=actor, snapshot=snapshot(tip)))


def author_fields(data):
    if data.get("review_status", "unreviewed") != "unreviewed" or data.get("reviewed_at"):
        raise ValidationError("Use the independent review queue for decisions.")
    return dict(**source_fields(data), editor_key=g.admin.account_key, reviewer_key=None)


def independent(tip):
    # A no-op resubmission cannot transfer authorship or grant the submitter approval rights.
    actor = g.admin.account_key
    if not tip.editor_key or actor == tip.editor_key:
        return False
    latest = KnowledgeChange.query.filter_by(record_key=tip.record_key, version=tip.content_version).first()
    return latest is not None and latest.actor_key != actor


def change(tip, data, action):
    version = data.get("content_version")
    if type(version) is not int or version != tip.content_version:
        return jsonify(error="Entry changed. Reload before continuing."), 409
    actor = g.admin.account_key
    if action in ("approve", "reject"):
        if tip.review_status != "pending" or not tip.editor_key:
            return jsonify(error="This version is not pending review."), 409
        if not independent(tip):
            return jsonify(error="A different administrator must review this version."), 403
        if data.get("confirmed") is not True:
            raise ValidationError("Confirm independent human review first.")
        if action == "approve":
            values = source_fields(dict(source_title=tip.source_title, source_url=tip.source_url,
                                        review_status="reviewed", reviewed_at=data.get("reviewed_at")))
        else:
            values = dict(review_status="rejected", reviewed_at=None)
        values["reviewer_key"] = actor
    elif action in ("save", "submit", "source"):
        values = author_fields(data)
        if action != "source":
            values.update(knowledge_values(dict(data, intent=tip.intent, entity=tip.entity)))
        changed = any(values.get(k, getattr(tip,k)) != getattr(tip,k)
                      for k in ("source_title","source_url","response_en","response_hi"))
        if not changed and tip.editor_key:
            values["editor_key"] = tip.editor_key
        if action == "submit" or tip.review_status in ("reviewed", "pending"):
            if action == "submit" and not (values["source_title"] and values["source_url"]):
                raise ValidationError("A source title and URL are required for review.")
            values["review_status"] = "pending"
        else:
            values["review_status"] = "draft"
    else:
        raise ValidationError("Unknown edit action.")
    original = snapshot(tip)
    modified = HealthKnowledge.query.filter_by(id=tip.id, content_version=version, record_key=tip.record_key).update(
        dict(values, content_version=version+1), synchronize_session=False)
    if not modified:
        db.session.rollback()
        return jsonify(error="Entry changed. Reload before continuing."), 409
    if not KnowledgeChange.query.filter_by(record_key=tip.record_key).first():
        db.session.add(KnowledgeChange(record_key=tip.record_key, version=version, actor_key=None,
                                       snapshot=original, action="baseline"))
    db.session.refresh(tip)
    record(tip, action, actor)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Entry changed. Reload before continuing."), 409
    return jsonify(snapshot(tip))


def register_reviews(app):
    @app.route("/api/admin/knowledge/<int:key>", methods=["GET","POST"])
    @admin_required
    def knowledge(key):
        tip = db.session.get(HealthKnowledge, key)
        if not tip:
            return jsonify(error="Entry not found."), 404
        if request.method == "POST":
            data = json_object()
            return change(tip, data, data.get("action"))
        staff = {u.account_key:u.email for u in User.query.filter_by(is_admin=True)}
        history = KnowledgeChange.query.filter_by(record_key=tip.record_key).order_by(KnowledgeChange.version.desc())
        return jsonify(**snapshot(tip), editor=staff.get(tip.editor_key), reviewer=staff.get(tip.reviewer_key),
                       can_review=tip.review_status == "pending" and independent(tip),
                       history=[dict(action=h.action, author=staff.get(h.actor_key), snapshot=h.snapshot,
                                     time=h.created.isoformat()+"Z") for h in history])

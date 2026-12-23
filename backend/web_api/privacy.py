"""Opt-in history. Transcripts are separate from usage events and never enter training."""
from datetime import datetime, timedelta, timezone
from secrets import token_hex
from uuid import uuid4

import click
from flask import jsonify, request, session
from flask_jwt_extended import current_user, jwt_required, unset_jwt_cookies
from werkzeug.security import check_password_hash, generate_password_hash

from auth import json_object
from throttle import limit
from dashboard import citation
from models import ChatEvent, ChatFeedback, Conversation, HealthKnowledge, SavedTurn, db
from validation import ValidationError, password_value, source_fields


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def purge():
    return Conversation.query.filter(Conversation.expires <= now()).delete(synchronize_session=False)


def owned():
    return Conversation.query.filter(Conversation.user_id == current_user.id, Conversation.expires > now())


def load_conversation(identifier):
    if not isinstance(identifier, str) or len(identifier) > 36:
        raise ValidationError("Invalid conversation.")
    return owned().filter_by(id=identifier).first()


def save_turn(thread, question, result, tip):
    # Recheck consent after inference. An explicit opt-in and save request are both required.
    db.session.refresh(current_user._get_current_object())
    if not current_user.history_days:
        return
    stamp = now()
    if thread:
        thread = load_conversation(thread.id)
        if not thread:
            return
    else:
        thread = Conversation(id=str(uuid4()), user_id=current_user.id, created=stamp,
                              expires=stamp + timedelta(days=current_user.history_days))
        db.session.add(thread)
        db.session.flush()
    db.session.add(SavedTurn(conversation_id=thread.id, question=question, created=stamp,
                             replies=[] if tip else result["messages"],
                             record_key=tip.record_key if tip else None,
                             version=tip.content_version if tip else None))
    result["conversation_id"] = thread.id


def details(thread):
    item = dict(id=thread.id, created=thread.created.isoformat()+"Z", expires=thread.expires.isoformat()+"Z")
    return item


def publishable(tip):
    if not tip or not tip.editor_key or not tip.reviewer_key or tip.editor_key == tip.reviewer_key:
        return False
    try:
        source_fields(citation(tip))
    except ValidationError:
        return False
    return tip.review_status == "reviewed"


def transcript(thread):
    turns = []
    for turn in SavedTurn.query.filter_by(conversation_id=thread.id).order_by(SavedTurn.id):
        messages, source = turn.replies, None
        if turn.record_key:
            tip = HealthKnowledge.query.filter_by(record_key=turn.record_key, content_version=turn.version,
                                                   review_status="reviewed").first()
            if publishable(tip):
                source = citation(tip)
                messages = [getattr(tip, "response_" + current_user.preferred_language)]
            else:
                messages = ["This version is no longer available."]
        turns.append(dict(question=turn.question, time=turn.created.isoformat()+"Z",
                          messages=messages, knowledge=source))
    return dict(**details(thread), turns=turns)


def verified(data):
    limit(current_user.account_key, "reauth")
    return check_password_hash(current_user.password_hash, password_value(data.get("password")))


def register_privacy(app, csrf):
    @app.cli.command("purge-history")
    def expire_history():
        n = purge()
        db.session.commit()
        click.echo(f"Removed {n} expired conversations.")

    @app.route("/api/history", methods=["GET", "PUT", "DELETE"])
    @csrf.exempt
    @jwt_required()
    def history():
        purge()
        if request.method == "PUT":
            data = json_object()
            days = data.get("days")
            if type(days) is not int or days not in (0, 7, 30) or (days and data.get("consent") is not True):
                raise ValidationError("Choose a retention period and confirm consent.")
            current_user.history_days = days
            if days:
                for thread in owned():
                    thread.expires = min(thread.expires, thread.created + timedelta(days=days))
                db.session.flush()
                purge()
            else:
                owned().delete(synchronize_session=False)
        if request.method == "DELETE":
            owned().delete(synchronize_session=False)
        db.session.commit()
        return jsonify(days=current_user.history_days, conversations=[
            details(c) for c in owned().order_by(Conversation.created.desc())])

    @app.route("/api/history/<identifier>", methods=["GET", "DELETE"])
    @csrf.exempt
    @jwt_required()
    def one_thread(identifier):
        thread = load_conversation(identifier)
        if not thread:
            return jsonify(msg="Conversation unavailable."), 404
        if request.method == "GET":
            return jsonify(transcript(thread))
        db.session.delete(thread)
        db.session.commit()
        return jsonify(msg="Conversation deleted.")

    @app.post("/api/account/password")
    @csrf.exempt
    @jwt_required()
    def password():
        data = json_object()
        if not verified(data):
            return jsonify(msg="Current password is incorrect."), 400
        new = password_value(data.get("new_password"), registering=True)
        if new == data["password"]:
            raise ValidationError("Choose a different password.")
        current_user.password_hash = generate_password_hash(new)
        current_user.session_key = token_hex(32)
        db.session.commit()
        session.clear()
        response = jsonify(msg="Password changed. Sign in again.")
        unset_jwt_cookies(response)
        return response

    @app.post("/api/account/export")
    @csrf.exempt
    @jwt_required()
    def export():
        if not verified(json_object()):
            return jsonify(msg="Current password is incorrect."), 400
        purge()
        db.session.commit()
        events = ChatEvent.query.filter_by(owner_ref=current_user.account_key)
        feedback = ChatFeedback.query.filter_by(user_id=current_user.id)
        response = jsonify(profile=dict(email=current_user.email, language=current_user.preferred_language,
                                        age_group=current_user.age_group, history_days=current_user.history_days),
                           conversations=[transcript(c) for c in owned()],
                           interactions=[{c.name: getattr(row,c.name) for c in ChatEvent.__table__.columns
                                          if c.name != "owner_ref"} for row in events],
                           feedback=[dict(interaction_id=r.interaction_id, rating=r.rating, timestamp=r.timestamp,
                                          comment=r.comment, question=r.user_message, reply=r.bot_response)
                                     for r in feedback])
        response.headers["Content-Disposition"] = 'attachment; filename="wellbot-export.json"'
        return response

    @app.delete("/api/account")
    @csrf.exempt
    @jwt_required()
    def delete():
        data = json_object()
        if data.get("confirmation") != "DELETE" or not verified(data):
            raise ValidationError("Enter your password and type DELETE to confirm.")
        if current_user.is_admin:
            return jsonify(msg="Staff accounts require a separate administrative removal process."), 409
        ChatFeedback.query.filter_by(user_id=current_user.id).delete()
        ChatEvent.query.filter_by(owner_ref=current_user.account_key).delete()
        db.session.delete(current_user._get_current_object())
        db.session.commit()
        session.clear()
        response = jsonify(msg="Account deleted.")
        unset_jwt_cookies(response)
        return response

import hmac
import os
import secrets
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, send_from_directory, url_for
from flask_jwt_extended import JWTManager, current_user, get_jwt, jwt_required
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

import rasa_client
from dashboard import citation, dashboard_data
from auth import admin_required, json_object, register_auth
from imports import register_imports
from models import ChatEvent, ChatFeedback, HealthKnowledge, TopicCount, db
from sqlalchemy.dialects.sqlite import insert
from reviews import author_fields, change, record, register_reviews
from privacy import load_conversation, publishable, register_privacy, save_turn
from validation import ValidationError, field, knowledge_values

BASE = Path(__file__).resolve().parent
FRONTEND = BASE.parent.parent / "frontend"


def secret(name, production):
    key_dir = os.getenv("WELLBOT_KEY_DIR")
    if key_dir:
        value = (Path(key_dir) / name).read_text(encoding="ascii").strip()
        if len(value) < 32:
            raise RuntimeError("Invalid key file")
        return value
    value = os.getenv(name, "")
    if not value.strip() or value.startswith("replace-with-"):
        if production:
            raise RuntimeError(f"Set {name} before starting production.")
        return secrets.token_hex(32)
    return value


def create_app(config=None):
    settings = config or {}
    production = os.getenv("APP_ENV", "development").lower() == "production"
    dist_dir = FRONTEND / "dist"
    use_react = not settings.get("LEGACY_UI") and (dist_dir / "index.html").is_file()
    app = Flask(
        __name__,
        template_folder=str(dist_dir if use_react else FRONTEND / "templates"),
        static_folder=str(dist_dir / "assets" if use_react else FRONTEND / "static"),
        static_url_path="/assets" if use_react else "/static",
    )
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", f"sqlite:///{(BASE / 'project.db').as_posix()}"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"hide_parameters": True},
        SECRET_KEY=secret("SECRET_KEY", production),
        JWT_SECRET_KEY=secret("JWT_SECRET_KEY", production),
        JWT_TOKEN_LOCATION=["headers", "cookies"],
        JWT_COOKIE_SECURE=production or os.getenv("JWT_COOKIE_SECURE", "").lower() in {"1", "true", "yes"},
        JWT_COOKIE_SAMESITE="Lax",
        JWT_COOKIE_CSRF_PROTECT=True,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15),
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=production,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=64 * 1024,
        ACTION_HEALTH_URL=os.getenv("ACTION_HEALTH_URL", "http://127.0.0.1:5055/health"),
        RASA_API_URL=os.getenv("RASA_API_URL", "http://127.0.0.1:5005/webhooks/rest/webhook"),
    )
    app.config.update(settings)
    if (production or os.getenv("WELLBOT_KEY_DIR")) and (
        len(app.config["SECRET_KEY"]) < 32 or len(app.config["JWT_SECRET_KEY"]) < 32
        or app.config["SECRET_KEY"] == app.config["JWT_SECRET_KEY"]
    ):
        raise RuntimeError("Use two distinct secrets of at least 32 characters.")
    app.config["PREVIEW"] = not production and (
        settings.get("TESTING", False) or (os.getenv("APP_ENV") == "development" and os.getenv("WELLBOT_PREVIEW") == "1")
    ) and not settings.get("REQUIRE_REVIEW")
    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite:///") or uri[10:].startswith("//") or "\\" in uri or "?" in uri:
        raise RuntimeError("Expected a local SQLite database")
    db.init_app(app)
    Migrate(app, db, directory=str(BASE / "migrations"))
    jwt = JWTManager(app)
    csrf = CSRFProtect()
    register_imports(app)

    def render_page(template, **context):
        return render_template("index.html") if use_react else render_template(template, **context)

    @app.before_request
    def nonce():
        g.nonce = secrets.token_urlsafe(24)

    @app.after_request
    def private_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-DNS-Prefetch-Control"] = "off"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self'; img-src 'self' data:; font-src 'self'; "
            "style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; "
            f"script-src 'self' 'nonce-{g.nonce}'; base-uri 'none'; form-action 'self'")
        return response

    csrf.init_app(app)

    def forget_context():
        rasa_client.forget(app.config["RASA_API_URL"], pseudonym(app, "login", get_jwt()["jti"]))

    register_auth(app, jwt, csrf, render_page, forget_context)
    register_privacy(app, csrf)
    register_reviews(app)
    register_routes(app, csrf, use_react, dist_dir, render_page)
    return app


def pseudonym(app, scope, value):
    key = app.config["SECRET_KEY"]
    return hmac.new(key.encode() if isinstance(key, str) else key,
                    f"{scope}:{value}".encode(), "sha256").hexdigest()


def register_routes(app, csrf, use_react, dist_dir, render_spa_or_template):
    @app.get("/vendor/inter.woff2")
    def legacy_font():
        return send_from_directory(FRONTEND / "node_modules/@fontsource-variable/inter/files",
                                   "inter-latin-wght-normal.woff2")

    @app.get("/vendor/chart.js")
    def legacy_chart():
        return send_from_directory(FRONTEND / "node_modules/chart.js/dist", "chart.umd.js")

    def react_asset(name):
        if not use_react:
            abort(404)
        return send_from_directory(dist_dir, name)

    @app.route('/favicon.svg')
    def favicon():
        return react_asset("favicon.svg")

    @app.route('/icons.svg')
    def icons_svg():
        return react_asset("icons.svg")

    @app.route('/')
    def index():
        if use_react:
            return render_template('index.html')
        return redirect(url_for('login_page'))

    @app.route('/login_page')
    def login_page():
        return render_spa_or_template('login.html')

    @app.route('/register_page')
    def register_page():
        return render_spa_or_template('register.html')

    @app.route('/chat_page')
    @jwt_required(locations=["cookies"])
    def chat_page():
        """Serves the main chat HTML page, passing current language."""
        return render_spa_or_template('chat.html', current_language=current_user.preferred_language)

    @app.route('/profile_page')
    @jwt_required(locations=["cookies"])
    def profile_page():
        return render_spa_or_template('profile.html')

    @app.get("/demo")
    def demo():
        if use_react and "topic" not in request.args:
            return redirect("/tour/index.html")
        return render_template("index.html") if use_react else abort(404)

    @app.get("/tour/<name>")
    def recorded_tour(name):
        return send_from_directory(dist_dir / "tour", name)

    @app.get("/privacy")
    @jwt_required(locations=["cookies"])
    def privacy_page():
        return render_spa_or_template("profile.html")

    @app.post('/chat')
    @csrf.exempt
    @jwt_required()
    def chat():
        data = json_object()
        identifier = data.get("conversation_id")
        thread = load_conversation(identifier) if identifier is not None else None
        if identifier is not None and not thread:
            return jsonify(error="Conversation unavailable."), 404
        context = field(data, "context", 64, optional=True)
        message = field(data, "message", 2000)
        message = " ".join(unicodedata.normalize("NFC", message).split())
        if message.startswith("/") or not message:
            raise ValidationError("Please send a question in plain language.")
        started = time.perf_counter()
        language = current_user.preferred_language
        interaction_id = str(uuid4())
        event = ChatEvent(interaction_id=interaction_id, owner_ref=current_user.account_key,
                          timestamp=datetime.now(timezone.utc), language=language)
        # Rasa context is scoped to one login. Analytics never receives the JWT or the sender.
        login = get_jwt()["jti"]
        sender = pseudonym(app, "login", login) + "." + pseudonym(app, "chat", login + ":" + context)
        tip = None
        try:
            reply = rasa_client.send(app.config["RASA_API_URL"], sender, message, language)
            event.input_language = reply.input_language
            if app.config["PREVIEW"]:
                event.intent = reply.intent
            elif not reply.intent:
                raise rasa_client.ChatError()
            reference = None
            if reply.knowledge_id is not None:
                tip = db.session.get(HealthKnowledge, reply.knowledge_id)
                # Reject a stale or misconfigured action database before attributing a source.
                if not tip or [getattr(tip, "response_" + language).strip()] != reply.messages:
                    raise rasa_client.ChatError()
                reference = citation(tip)
                if app.config["PREVIEW"]:
                    event.knowledge_id, event.content_version = tip.id, tip.content_version
                elif not publishable(tip):
                    raise rasa_client.ChatError()
            event.method = reply.method
            event.outcome = reply.outcome
            result = dict(messages=reply.messages, reply="\n".join(reply.messages), knowledge=reference,
                          method=event.method, preview=app.config["PREVIEW"])
            if data.get("save") is True and current_user.history_days:
                save_turn(thread, message, result, tip)
            if tip and not app.config["PREVIEW"]:
                # Daily aggregates have no sender, interaction, account, or exact time.
                add = insert(TopicCount).values(day=event.timestamp.date(), topic=tip.entity, requests=1)
                db.session.execute(add.on_conflict_do_update(index_elements=["day", "topic"],
                                   set_={"requests": TopicCount.requests + 1}))
            status = 200
        except rasa_client.ChatError as exc:
            event.outcome = "failed"
            result, status = {"error": str(exc)}, exc.status
        event.latency_ms = round((time.perf_counter() - started) * 1000)
        db.session.add(event)
        db.session.commit()
        return jsonify(**result, interaction_id=interaction_id, outcome=event.outcome), status

    @app.get('/health')
    def health():
        return jsonify(status="ok")

    @app.get('/ready')
    def readiness():
        checks = rasa_client.dependencies(app.config)
        try:
            db.session.query(ChatEvent.method, ChatEvent.input_language).first()
            db.session.query(ChatFeedback.interaction_id).first()
            checks["database"] = db.session.query(HealthKnowledge.review_status).first() is not None
        except SQLAlchemyError:
            db.session.rollback()
            checks["database"] = False
        ok = all(checks.values())
        return jsonify(status="ready" if ok else "unavailable", checks=checks), 200 if ok else 503

    @app.post('/feedback')
    @csrf.exempt
    @jwt_required()
    def feedback():
        data = json_object()
        rating = field(data, "rating", 10)
        if rating not in {"good", "bad"}:
            raise ValidationError("Invalid rating.")
        interaction_id = field(data, "interaction_id", 36)
        event = ChatEvent.query.filter_by(interaction_id=interaction_id,
                                          owner_ref=current_user.account_key).first()
        if not event or event.outcome == "failed":
            return jsonify(error="Interaction unavailable."), 404
        db.session.add(ChatFeedback(
            user_id=current_user.id, interaction_id=interaction_id,
            # Legacy non-null columns remain for old feedback. Never copy browser text.
            user_message="", bot_response="", rating=rating,
            comment=None,
        ))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            if ChatFeedback.query.filter_by(interaction_id=interaction_id).first():
                return jsonify(error="Feedback already recorded."), 409
            raise
        return jsonify(msg="Feedback saved"), 201

    # --- ADMIN DASHBOARD ROUTES ---

    @app.route('/admin', methods=['GET'])
    def admin_index_redirect():
        if use_react:
            return render_template('index.html')
        return redirect(url_for('admin_login'))

    @app.route('/admin/dashboard')
    @admin_required
    def admin_dashboard():
        """Shows the main admin dashboard with analytics."""
        if use_react:
            return render_template('index.html')

        return render_template("admin_dashboard.html", **dashboard_data())

    @app.get('/api/admin/dashboard_data')
    @admin_required
    def api_admin_dashboard_data():
        return jsonify(**dashboard_data(), admin_email=g.admin.email)

    @app.post('/admin/tips/<int:id>/source')
    @admin_required
    def update_source(id):
        tip = db.session.get(HealthKnowledge, id)
        if not tip:
            return jsonify(error="Tip not found."), 404
        data = json_object()
        if "review_status" not in data:
            raise ValidationError("Choose a review status.")
        author_fields(data)
        return change(tip, data, "source")

    @app.post('/admin/add_tip')
    @admin_required
    def admin_add_tip():
        try:
            data = json_object() if request.is_json else request.form
            new_tip = HealthKnowledge(**knowledge_values(data), **author_fields(data))
            new_tip.review_status = "draft" if data.get("action") == "save" else "unreviewed"
            db.session.add(new_tip)
            db.session.flush()
            record(new_tip, "created", g.admin.account_key)
            db.session.commit()
        except (ValidationError, IntegrityError) as exc:
            db.session.rollback()
            duplicate = isinstance(exc, IntegrityError)
            message = "A tip already exists for this topic." if duplicate else str(exc)
            if request.is_json:
                return jsonify(error=message), 409 if duplicate else 400
            flash(message, "error")
        else:
            if request.is_json:
                return jsonify(msg="Health tip added successfully!", id=new_tip.id), 201
            flash("Health tip added successfully!", "success")
        return redirect(url_for("admin_dashboard"))


    @app.post('/admin/delete_tip/<int:id>')
    @admin_required
    def admin_delete_tip(id):
        tip = db.session.get(HealthKnowledge, id)
        if not tip:
            if request.is_json:
                return jsonify(error="Tip not found."), 404
            flash("Tip not found.", "error")
        else:
            if tip.review_status in ("pending", "reviewed"):
                return jsonify(error="Withdraw this entry through review before removal."), 409
            tip.content_version += 1
            record(tip, "deleted", g.admin.account_key)
            db.session.delete(tip)
            db.session.commit()
            if request.is_json:
                return jsonify(msg="Health tip deleted successfully.")
            flash("Health tip deleted successfully.", "success")
        return redirect(url_for("admin_dashboard"))


app = create_app()

if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "5000")), host="127.0.0.1")

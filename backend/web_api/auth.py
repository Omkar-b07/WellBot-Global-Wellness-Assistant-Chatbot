"""Browser sessions, user JWTs, and explicit administrator provisioning."""
from functools import wraps

import click
from flask import flash, g, jsonify, redirect, request, session, url_for
from flask_jwt_extended import (
    create_access_token, current_user, jwt_required, set_access_cookies, unset_jwt_cookies,
)
from flask_wtf.csrf import CSRFError, generate_csrf
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from models import User, db
from throttle import limit, register_limits
from validation import ValidationError, email_address, password_value, preferences


def json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Expected a JSON object.")
    return data


def is_admin_api():
    return request.is_json or request.path.startswith("/api/") or (
        request.accept_mimetypes.best == "application/json"
    )


def admin_required(view):
    @wraps(view)
    def check(*args, **kwargs):
        admin_id = session.get("admin_id")
        admin = db.session.get(User, admin_id) if isinstance(admin_id, int) else None
        if not admin or not admin.is_admin or session.get("version") != admin.session_key:
            session.pop("admin_id", None)
            if is_admin_api():
                return jsonify(msg="Administrator access required."), 403 if admin else 401
            return redirect(url_for("admin_login"))
        g.admin = admin
        return view(*args, **kwargs)
    return check


def register_auth(app, jwt, csrf, render_page, forget_context):
    register_limits(app)

    @app.errorhandler(ValidationError)
    def invalid_input(exc):
        return jsonify(msg=str(exc)), 400

    @app.errorhandler(CSRFError)
    def csrf_error(_):
        return jsonify(msg="Request verification failed. Refresh and retry."), 400

    @app.errorhandler(SQLAlchemyError)
    def database_error(_):
        db.session.rollback()
        app.logger.error("Database request failed.")
        return jsonify(msg="Database operation failed."), 500

    @app.get("/api/csrf")
    def form_token():
        # A session token for login, registration and admin requests only.
        response = jsonify(csrf_token=generate_csrf())
        response.headers["Cache-Control"] = "no-store"
        return response

    def auth_error():
        if request.endpoint in {"chat_page", "profile_page", "privacy_page"}:
            return redirect(url_for("login_page"))
        return jsonify(msg="Session invalid or expired. Please sign in again."), 401

    @jwt.unauthorized_loader
    @jwt.invalid_token_loader
    def invalid_token(_):
        return auth_error()

    @jwt.expired_token_loader
    @jwt.user_lookup_error_loader
    def missing_user_or_expired(_header, _payload):
        return auth_error()

    @jwt.user_lookup_loader
    def lookup_user(_header, payload):
        identity = payload.get("sub")
        if not isinstance(identity, str) or not identity.isascii() or not identity.isdigit() or len(identity) > 18:
            return None
        user = db.session.get(User, int(identity))
        return user if user and user.session_key and user.session_key == payload.get("version") else None

    @app.post("/register")
    def register():
        data = json_object()
        email = email_address(data.get("email"))
        password = password_value(data.get("password"), registering=True)
        options = preferences(data)
        limit(email, "registration")
        # Ignore privilege fields from the browser, including on an empty database.
        if User.query.filter_by(email=email).first():
            return jsonify(msg="Email already exists"), 409
        user = User(email=email, password_hash=generate_password_hash(password), is_admin=False, **options)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return jsonify(msg="Email already exists"), 409
        return jsonify(msg="User created successfully"), 201

    def authenticate(data):
        email = email_address(data.get("email"))
        password = password_value(data.get("password"))
        limit(email, "login")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            return user
        return None

    @app.post("/login")
    def login():
        user = authenticate(json_object())
        if not user:
            return jsonify(msg="Bad email or password"), 401
        # Keep the JWT in its HttpOnly cookie, out of JavaScript and JSON.
        response = jsonify(msg="Login successful")
        set_access_cookies(response, create_access_token(identity=str(user.id), additional_claims={"version": user.session_key}))
        return response

    # JWT endpoints use Flask-JWT-Extended's double-submit CSRF check.
    # Flask-WTF protects all other writes, including administrator forms.
    @app.post("/logout")
    @csrf.exempt
    @jwt_required()
    def logout():
        response = jsonify(msg="Logout successful")
        unset_jwt_cookies(response)
        forget_context()
        return response

    @app.route("/profile", methods=["GET", "PUT"])
    @csrf.exempt
    @jwt_required()
    def profile():
        if request.method == "GET":
            profile = dict(email=current_user.email, age_group=current_user.age_group,
                           preferred_language=current_user.preferred_language)
            if app.config["PREVIEW"]:
                profile["preview"] = True
            return jsonify(profile)
        data = json_object()
        values = preferences(data)
        if not values or set(values) != set(data):
            raise ValidationError("Only language and age group can be changed.")
        for key, value in values.items():
            setattr(current_user, key, value)
        db.session.commit()
        return jsonify(msg="Profile updated successfully")

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "GET":
            return render_page("admin_login.html")
        session.pop("admin_id", None)
        user = authenticate(json_object() if request.is_json else request.form)
        if not user or not user.is_admin:
            if request.is_json:
                return jsonify(msg="Invalid administrator credentials."), 401
            flash("Invalid administrator credentials.", "error")
            return redirect(url_for("admin_login"))
        session.clear()
        session.permanent = True
        session["admin_id"] = user.id
        session["version"] = user.session_key
        if request.is_json:
            return jsonify(msg="Login successful")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/logout")
    @admin_required
    def admin_logout():
        session.clear()
        if is_admin_api():
            return jsonify(msg="Logged out successfully")
        return redirect(url_for("admin_login"))

    @app.cli.command("create-admin")
    @click.option("--email", prompt="Admin email")
    def create_admin(email):
        """Create a new administrator. Never promote an existing account implicitly."""
        try:
            email = email_address(email)
            password = password_value(
                click.prompt("Password", hide_input=True, confirmation_prompt=True), registering=True
            )
            if User.query.filter_by(email=email).first():
                raise click.ClickException("An account with that email already exists.")
            db.session.add(User(email=email, password_hash=generate_password_hash(password), is_admin=True))
            db.session.commit()
        except ValidationError as exc:
            raise click.ClickException(str(exc)) from None
        except SQLAlchemyError:
            db.session.rollback()
            raise click.ClickException("Unable to create administrator. Check migrations and account uniqueness.") from None
        click.echo("Administrator created.")

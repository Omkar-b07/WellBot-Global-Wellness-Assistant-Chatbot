import secrets
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from models import db


@pytest.fixture
def make_app(tmp_path):
    apps = []

    def factory(filename="isolated.db", **options):
        path = tmp_path / filename
        instance = create_app({
            "TESTING": True,
            "SECRET_KEY": secrets.token_hex(32),
            "JWT_SECRET_KEY": secrets.token_hex(32),
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path.as_posix()}",
            **options,
        })
        apps.append(instance)
        return instance

    yield factory
    for instance in apps:
        with instance.app_context():
            db.session.remove()
            db.engine.dispose()


def command(app, *args, user_input=None):
    result = app.test_cli_runner().invoke(args=list(args), input=user_input)
    assert result.exit_code == 0, type(result.exception).__name__
    return result.output


@pytest.fixture
def app(make_app):
    instance = make_app()
    command(instance, "db", "upgrade")
    return instance


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def account():
    return {"email": "student@example.invalid", "password": secrets.token_urlsafe(24)}


def session_headers(client, origin="http://localhost"):
    response = client.get("/api/csrf", base_url=origin)
    assert response.status_code == 200 and "no-store" in response.cache_control
    return {"X-CSRF-TOKEN": response.json["csrf_token"], "Referer": origin + "/"}


def post_session(client, path, data, origin="http://localhost"):
    return client.post(path, json=data, headers=session_headers(client, origin), base_url=origin)


def jwt_headers(client):
    return {"X-CSRF-TOKEN": client.get_cookie("csrf_access_token").value}


def register_and_login(client, account, origin="http://localhost"):
    assert post_session(client, "/register", account, origin).status_code == 201
    response = post_session(client, "/login", account, origin)
    assert response.status_code == 200
    assert "access_token" not in response.json
    return jwt_headers(client)


def make_admin(app, account):
    password = account["password"]
    return command(app, "create-admin", "--email", account["email"], user_input=f"{password}\n{password}\n")

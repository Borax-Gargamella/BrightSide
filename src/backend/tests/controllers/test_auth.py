"""Part 2 of issue #12: login_required and role_required on dummy test routes."""

import pytest
from flask import g, jsonify

from app import create_app
from config import TestConfig
from controllers.auth import login_required, role_required
from extensions import db
from models import Role
from seed import SEED_PASSWORD, seed_database


@pytest.fixture
def auth_app():
    app = create_app(TestConfig)

    @app.get("/test/any-user")
    @login_required
    def any_user():
        return jsonify({"role": g.user["role"].value, "userId": g.user["user_id"]})

    @app.get("/test/municipality-or-region")
    @role_required(Role.MUNICIPALITY, Role.REGION)
    def municipality_or_region():
        return jsonify({"role": g.user["role"].value})

    with app.app_context():
        db.create_all()
        seed_database()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(auth_app):
    return auth_app.test_client()


def token_of(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return response.get_json()["token"]


def get(client, path, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.get(path, headers=headers)


def test_rf_gu_1_login_required_stores_the_user_in_g(client):
    response = get(client, "/test/any-user", token_of(client, "giulia@example.com"))

    assert response.status_code == 200
    assert response.get_json()["role"] == "CITIZEN"
    assert isinstance(response.get_json()["userId"], int)


def test_rf_gu_1_login_required_without_token_gives_401(client):
    response = get(client, "/test/any-user")

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    "username", ["comune.cicciano@example.com", "regione.campania@example.com"]
)
def test_rf_gu_1_role_required_lets_the_allowed_roles_through(client, username):
    response = get(client, "/test/municipality-or-region", token_of(client, username))

    assert response.status_code == 200


@pytest.mark.parametrize(
    "username", ["giulia@example.com", "solesud@example.com", "admin@example.com"]
)
def test_rf_gu_1_role_required_with_the_wrong_role_gives_403(client, username):
    response = get(client, "/test/municipality-or-region", token_of(client, username))

    assert response.status_code == 403
    assert response.get_json()["error"] == {
        "code": "FORBIDDEN",
        "message": "Operazione non consentita",
        "fields": [],
    }


def test_rf_gu_1_role_required_without_token_gives_401_not_403(client):
    assert get(client, "/test/municipality-or-region").status_code == 401


def test_rf_gu_4_role_required_rejects_a_logged_out_token(client):
    token = token_of(client, "comune.cicciano@example.com")
    client.post("/api/user/logout", headers={"Authorization": f"Bearer {token}"})

    assert get(client, "/test/municipality-or-region", token).status_code == 401


def test_rf_gu_1_the_app_keeps_one_service_for_every_request(auth_app):
    from controllers.auth import SERVICE_KEY

    with auth_app.app_context():
        first = auth_app.extensions[SERVICE_KEY]
    with auth_app.app_context():
        assert auth_app.extensions[SERVICE_KEY] is first


def test_rf_gu_1_create_app_refuses_an_empty_secret_key():
    class NoSecretConfig(TestConfig):
        SECRET_KEY = None

    with pytest.raises(ValueError):
        create_app(NoSecretConfig)

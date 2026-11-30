"""Part 2 of issue #12: login, logout and me endpoints on the seed data (SQLite)."""

import pytest

from models import Credentials, Municipality
from models.credentials import Role
from seed import SEED_PASSWORD, seed_database

ACCOUNTS = [
    ("admin@example.com", "ADMIN"),
    ("regione.campania@example.com", "REGION"),
    ("comune.cicciano@example.com", "MUNICIPALITY"),
    ("solesud@example.com", "INSTALLER"),
    ("giulia@example.com", "CITIZEN"),
]


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def login(client, username, password=SEED_PASSWORD):
    return client.post("/api/user/login", json={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def error_of(response):
    return response.get_json()["error"]


@pytest.mark.parametrize(("username", "role"), ACCOUNTS)
def test_rf_gu_1_login_of_each_role(client, seeded, username, role):
    response = login(client, username)

    assert response.status_code == 200
    body = response.get_json()
    assert set(body) == {"token", "role", "userId"}
    assert body["role"] == role
    assert (body["userId"] is None) == (role == "ADMIN")

    me = client.get("/api/user/me", headers=bearer(body["token"]))
    assert me.status_code == 200
    expected = {"role": role, "userId": body["userId"]}
    if role == "CITIZEN":
        expected |= {
            "firstName": "Giulia",
            "lastName": "Esposito",
            "email": "giulia@example.com",
            "municipality": "Cicciano",
            "province": "NA",
        }
    assert me.get_json() == expected


def test_rf_gu_1_login_returns_the_profile_id(client, seeded):
    credentials = seeded.session.query(Credentials).filter_by(
        username="comune.cicciano@example.com"
    )
    municipality = seeded.session.query(Municipality).filter_by(credentials_id=credentials.one().id)

    body = login(client, "comune.cicciano@example.com").get_json()

    assert body["userId"] == municipality.one().id


def test_rf_gu_1_login_of_credentials_without_profile_gives_500(client, seeded):
    # Same password as the seed accounts, but no citizen row.
    giulia = seeded.session.query(Credentials).filter_by(username="giulia@example.com").one()
    seeded.session.add(
        Credentials(
            username="orphan@example.com",
            password_hash=giulia.password_hash,
            role=Role.CITIZEN,
        )
    )
    seeded.session.commit()

    response = login(client, "orphan@example.com")

    assert response.status_code == 500
    assert error_of(response)["code"] == "INTERNAL_ERROR"
    assert "token" not in response.get_json()


def test_rf_gu_1_wrong_password_gives_401(client, seeded):
    response = login(client, "giulia@example.com", "wrong-password")

    assert response.status_code == 401
    assert error_of(response) == {
        "code": "UNAUTHORIZED",
        "message": "Credenziali non valide",
        "fields": [],
    }


def test_rf_gu_1_unknown_user_gives_the_same_401(client, seeded):
    response = login(client, "nobody@example.com")

    assert response.status_code == 401
    assert error_of(response)["message"] == "Credenziali non valide"


def test_rf_gu_1_disabled_account_gives_403(client, seeded):
    giulia = seeded.session.query(Credentials).filter_by(username="giulia@example.com").one()
    giulia.active = False
    seeded.session.commit()

    response = login(client, "giulia@example.com")

    assert response.status_code == 403
    assert error_of(response)["code"] == "FORBIDDEN"
    assert error_of(response)["message"] == "Account disabilitato"


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        ({}, ["username", "password"]),
        ({"username": "giulia@example.com"}, ["password"]),
        ({"username": "  ", "password": SEED_PASSWORD}, ["username"]),
        ({"username": 5, "password": ["x"]}, ["username", "password"]),
    ],
)
def test_rf_gu_1_missing_fields_give_400_with_the_fields(client, seeded, body, fields):
    response = client.post("/api/user/login", json=body)

    assert response.status_code == 400
    assert error_of(response)["code"] == "INVALID_DATA"
    assert error_of(response)["fields"] == fields


def test_rf_gu_1_login_without_json_body_gives_400(client, seeded):
    response = client.post("/api/user/login", data="username=x", content_type="text/plain")

    assert response.status_code == 400
    assert error_of(response)["fields"] == ["username", "password"]


def test_rf_gu_1_username_is_trimmed(client, seeded):
    response = login(client, "  giulia@example.com ")

    assert response.status_code == 200


def test_rf_gu_1_username_ignores_the_case(client, seeded):
    response = login(client, "Giulia@Example.com")

    assert response.status_code == 200
    assert response.get_json()["role"] == "CITIZEN"


def test_rf_gu_1_password_of_spaces_is_not_a_missing_field(client, seeded):
    response = login(client, "giulia@example.com", password="   ")

    assert response.status_code == 401
    assert error_of(response)["message"] == "Credenziali non valide"


def test_rf_gu_1_password_hash_is_never_returned(client, seeded):
    giulia = seeded.session.query(Credentials).filter_by(username="giulia@example.com").one()

    response = login(client, "giulia@example.com")

    assert giulia.password_hash not in response.get_data(as_text=True)


@pytest.mark.parametrize("path", ["/api/user/me", "/api/user/logout"])
def test_rf_gu_1_no_token_gives_401(client, seeded, path):
    response = client.open(path, method="GET" if path.endswith("me") else "POST")

    assert response.status_code == 401
    assert error_of(response)["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    "header",
    ["Bearer", "Bearer   ", "Basic abc", "token-without-scheme", "Bearer not-a-token"],
)
def test_rf_gu_1_bad_authorization_header_gives_401(client, seeded, header):
    response = client.get("/api/user/me", headers={"Authorization": header})

    assert response.status_code == 401


def test_rf_gu_4_logout_gives_204_and_the_token_stops_working(client, seeded):
    token = login(client, "giulia@example.com").get_json()["token"]

    response = client.post("/api/user/logout", headers=bearer(token))

    assert response.status_code == 204
    assert response.get_data() == b""
    assert client.get("/api/user/me", headers=bearer(token)).status_code == 401
    assert client.post("/api/user/logout", headers=bearer(token)).status_code == 401


def test_rf_gu_4_logout_keeps_the_other_sessions(client, seeded):
    phone = login(client, "giulia@example.com").get_json()["token"]
    tablet = login(client, "giulia@example.com").get_json()["token"]

    client.post("/api/user/logout", headers=bearer(phone))

    assert client.get("/api/user/me", headers=bearer(tablet)).status_code == 200


def test_rf_gu_1_me_has_no_personal_data_for_other_roles(client, seeded):
    token = login(client, "comune.cicciano@example.com").get_json()["token"]

    body = client.get("/api/user/me", headers=bearer(token)).get_json()

    assert set(body) == {"role", "userId"}

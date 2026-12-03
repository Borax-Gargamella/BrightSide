"""Issue #36: endpoints of the admin for the regions (RF_GA_1) on the seed data (SQLite)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash

from models import Credentials, Region
from seed import SEED_PASSWORD, seed_database

PATH = "/api/admin/regions"
LAZIO = {"name": "Regione Lazio", "email": "regione.lazio@example.com"}


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def login(client, username, password=SEED_PASSWORD):
    response = client.post("/api/user/login", json={"username": username, "password": password})
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


@pytest.fixture
def admin(client, seeded):
    return login(client, "admin@example.com")


def counts():
    return Region.query.count(), Credentials.query.count()


def test_rf_ga_1_create_region_returns_201_in_camel_case(client, seeded, admin):
    response = client.post(PATH, json=LAZIO, headers=admin)

    assert response.status_code == 201
    result = response.get_json()
    assert set(result) == {"regionId", "username", "password", "message"}
    assert result["username"] == "regione.lazio@example.com"
    assert result["message"] == "Regione registrata con successo"
    region = seeded.session.get(Region, result["regionId"])
    assert region.name == "Regione Lazio"
    assert check_password_hash(region.credentials.password_hash, result["password"])


def test_rf_ga_1_the_new_region_can_log_in(client, admin):
    result = client.post(PATH, json=LAZIO, headers=admin).get_json()

    response = client.post(
        "/api/user/login", json={"username": result["username"], "password": result["password"]}
    )

    assert response.status_code == 200
    assert response.get_json()["role"] == "REGION"
    assert response.get_json()["userId"] == result["regionId"]


def test_rf_ga_1_other_keys_of_the_body_are_ignored(client, seeded, admin):
    body = LAZIO | {"id": 1, "credentialsId": 1, "role": "ADMIN"}

    result = client.post(PATH, json=body, headers=admin).get_json()

    region = seeded.session.get(Region, result["regionId"])
    assert region.id != 1
    assert region.credentials.role.value == "REGION"


def test_rf_ga_1_duplicate_email_gives_409(client, seeded, admin):
    before = counts()

    response = client.post(
        PATH, json=LAZIO | {"email": "regione.campania@example.com"}, headers=admin
    )

    assert response.status_code == 409
    assert response.get_json() == {
        "error": {
            "code": "CONFLICT",
            "message": "Indirizzo e-mail già registrato",
            "fields": ["email"],
        }
    }
    assert counts() == before


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        ({"email": "regione.lazio@example.com"}, ["name"]),
        ({"name": "Regione Lazio"}, ["email"]),
        ({"name": "Regione Lazio", "email": "lazio"}, ["email"]),
        ({}, ["name", "email"]),
    ],
)
def test_rf_ga_1_missing_field_gives_400(client, seeded, admin, body, fields):
    before = counts()

    response = client.post(PATH, json=body, headers=admin)

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "INVALID_DATA"
    assert error["fields"] == fields
    assert counts() == before


def test_rf_ga_1_body_that_is_not_json_lists_every_field(client, admin):
    response = client.post(PATH, data="name=Lazio", headers=admin)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["name", "email"]


def test_rf_ga_1_unreachable_database_gives_503(client, seeded, admin):
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with patch.object(seeded.session, "commit", side_effect=lost):
        response = client.post(PATH, json=LAZIO, headers=admin)

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "DATABASE_CONNECTION_ERROR"


def test_rf_ga_1_list_regions_in_camel_case(client, seeded, admin):
    response = client.get(PATH, headers=admin)

    assert response.status_code == 200
    campania = Region.query.one()
    assert response.get_json() == [
        {"id": campania.id, "name": "Regione Campania", "email": "regione.campania@example.com"}
    ]


def test_rf_ga_1_new_region_appears_in_the_list(client, admin):
    client.post(PATH, json=LAZIO, headers=admin)

    names = [region["name"] for region in client.get(PATH, headers=admin).get_json()]

    assert names == ["Regione Campania", "Regione Lazio"]


@pytest.mark.parametrize(
    "username",
    [
        "regione.campania@example.com",
        "comune.cicciano@example.com",
        "solesud@example.com",
        "giulia@example.com",
    ],
)
def test_rf_ga_1_only_the_admin_may_use_the_endpoints(client, seeded, username):
    headers = login(client, username)
    before = counts()

    assert client.post(PATH, json=LAZIO, headers=headers).status_code == 403
    assert client.get(PATH, headers=headers).status_code == 403
    assert counts() == before


def test_rf_ga_1_no_token_gives_401(client, seeded):
    assert client.post(PATH, json=LAZIO).status_code == 401
    assert client.get(PATH).status_code == 401

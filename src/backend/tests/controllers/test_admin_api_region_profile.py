"""Issue #38: the admin changes a region and its credentials (RF_GA_2), on the seed data."""

import logging
from unittest.mock import patch

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError
from werkzeug.security import check_password_hash

from models import Credentials, Region
from seed import SEED_PASSWORD, seed_database

CAMPANIA_EMAIL = "regione.campania@example.com"
NEW_PROFILE = {"name": "Regione Campania - Giunta", "email": "giunta.campania@example.com"}
UNKNOWN_ID = 999999


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def login_response(client, username, password=SEED_PASSWORD):
    return client.post("/api/user/login", json={"username": username, "password": password})


def login(client, username, password=SEED_PASSWORD):
    token = login_response(client, username, password).get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin(client, seeded):
    return login(client, "admin@example.com")


@pytest.fixture
def campania(seeded) -> int:
    return Region.query.filter_by(email=CAMPANIA_EMAIL).one().id


def region_path(region_id):
    return f"/api/admin/regions/{region_id}"


def credentials_path(region_id):
    return f"/api/admin/regions/{region_id}/credentials"


def saved_region(session, region_id):
    session.expire_all()
    region = session.get(Region, region_id)
    return region.name, region.email, region.credentials.username, region.credentials.password_hash


def test_rf_ga_2_put_region_returns_200_in_camel_case(client, seeded, admin, campania):
    response = client.put(region_path(campania), json=NEW_PROFILE, headers=admin)

    assert response.status_code == 200
    assert response.get_json() == {
        "id": campania,
        "name": "Regione Campania - Giunta",
        "email": "giunta.campania@example.com",
        "message": "Regione aggiornata con successo",
    }
    name, email, username, _ = saved_region(seeded.session, campania)
    assert (name, email, username) == (
        "Regione Campania - Giunta",
        "giunta.campania@example.com",
        "giunta.campania@example.com",
    )


def test_rf_ga_2_new_email_logs_in_and_old_email_does_not(client, admin, campania):
    client.put(region_path(campania), json=NEW_PROFILE, headers=admin)

    new = login_response(client, NEW_PROFILE["email"])
    old = login_response(client, CAMPANIA_EMAIL)

    assert new.status_code == 200
    assert new.get_json()["role"] == "REGION"
    assert new.get_json()["userId"] == campania
    assert old.status_code == 401


def test_rf_ga_2_other_keys_of_the_body_are_ignored(client, seeded, admin, campania):
    body = NEW_PROFILE | {"id": 1, "password": "Hacked123!", "role": "ADMIN"}

    response = client.put(region_path(campania), json=body, headers=admin)

    assert response.status_code == 200
    region = seeded.session.get(Region, campania)
    assert region.credentials.role.value == "REGION"
    assert check_password_hash(region.credentials.password_hash, SEED_PASSWORD)


def test_rf_ga_2_own_email_is_not_a_conflict(client, admin, campania):
    response = client.put(
        region_path(campania),
        json={"name": "Regione Campania", "email": "Regione.Campania@example.com"},
        headers=admin,
    )

    assert response.status_code == 200
    assert response.get_json()["email"] == CAMPANIA_EMAIL


@pytest.mark.parametrize("email", ["admin@example.com", "comune.cicciano@example.com"])
def test_rf_ga_2_email_of_another_account_gives_409(client, seeded, admin, campania, email):
    before = saved_region(seeded.session, campania)

    response = client.put(region_path(campania), json=NEW_PROFILE | {"email": email}, headers=admin)

    assert response.status_code == 409
    assert response.get_json() == {
        "error": {
            "code": "CONFLICT",
            "message": "Indirizzo e-mail già registrato",
            "fields": ["email"],
        }
    }
    assert saved_region(seeded.session, campania) == before


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        ({"email": "giunta.campania@example.com"}, ["name"]),
        ({"name": "Regione Campania", "email": "campania"}, ["email"]),
        ({}, ["name", "email"]),
    ],
)
def test_rf_ga_2_missing_field_gives_400(client, seeded, admin, campania, body, fields):
    before = saved_region(seeded.session, campania)

    response = client.put(region_path(campania), json=body, headers=admin)

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "INVALID_DATA"
    assert error["fields"] == fields
    assert saved_region(seeded.session, campania) == before


def test_rf_ga_2_body_that_is_not_json_lists_every_field(client, admin, campania):
    response = client.put(region_path(campania), data="name=Campania", headers=admin)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["name", "email"]


def test_rf_ga_2_unknown_id_gives_404(client, admin):
    for response in (
        client.put(region_path(UNKNOWN_ID), json=NEW_PROFILE, headers=admin),
        client.put(region_path(UNKNOWN_ID), json={}, headers=admin),
        client.post(credentials_path(UNKNOWN_ID), headers=admin),
    ):
        assert response.status_code == 404
        assert response.get_json() == {
            "error": {"code": "NOT_FOUND", "message": "Regione non trovata", "fields": []}
        }


def test_rf_ga_2_regenerated_password_works_and_old_one_does_not(client, admin, campania):
    response = client.post(credentials_path(campania), headers=admin)

    assert response.status_code == 200
    result = response.get_json()
    assert set(result) == {"regionId", "username", "password", "message"}
    assert result["regionId"] == campania
    assert result["username"] == CAMPANIA_EMAIL
    assert result["message"] == "Nuove credenziali generate con successo"
    new = login_response(client, CAMPANIA_EMAIL, result["password"])
    assert new.status_code == 200
    assert new.get_json()["userId"] == campania
    assert login_response(client, CAMPANIA_EMAIL).status_code == 401


def test_rf_ga_2_regenerated_password_is_saved_only_as_a_hash(client, seeded, admin, campania):
    password = client.post(credentials_path(campania), headers=admin).get_json()["password"]

    hashes = [credentials.password_hash for credentials in Credentials.query.all()]
    assert password not in hashes
    _, _, _, password_hash = saved_region(seeded.session, campania)
    assert check_password_hash(password_hash, password)


def test_rf_ga_2_regenerated_password_is_never_logged(client, admin, campania, caplog):
    with caplog.at_level(logging.DEBUG):
        password = client.post(credentials_path(campania), headers=admin).get_json()["password"]

    assert password not in caplog.text


def test_rf_ga_2_unreachable_database_gives_503(client, seeded, admin, campania):
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with patch.object(seeded.session, "commit", side_effect=lost):
        responses = (
            client.put(region_path(campania), json=NEW_PROFILE, headers=admin),
            client.post(credentials_path(campania), headers=admin),
        )

    for response in responses:
        assert response.status_code == 503
        assert response.get_json()["error"]["code"] == "DATABASE_CONNECTION_ERROR"


def test_rf_ga_2_refused_write_gives_500(client, seeded, admin, campania):
    refused = IntegrityError("UPDATE", {}, Exception("refused"))
    before = saved_region(seeded.session, campania)

    with patch.object(seeded.session, "commit", side_effect=refused):
        responses = (
            client.put(region_path(campania), json=NEW_PROFILE, headers=admin),
            client.post(credentials_path(campania), headers=admin),
        )

    for response in responses:
        assert response.status_code == 500
        assert response.get_json()["error"]["code"] == "DATA_PERSISTENCE_ERROR"
    assert saved_region(seeded.session, campania) == before


@pytest.mark.parametrize(
    "username",
    [
        "regione.campania@example.com",
        "comune.cicciano@example.com",
        "solesud@example.com",
        "giulia@example.com",
    ],
)
def test_rf_ga_2_only_the_admin_may_use_the_endpoints(client, seeded, campania, username):
    headers = login(client, username)
    before = saved_region(seeded.session, campania)

    for response in (
        client.put(region_path(campania), json=NEW_PROFILE, headers=headers),
        client.post(credentials_path(campania), headers=headers),
    ):
        assert response.status_code == 403
        assert response.get_json()["error"]["message"] == "Operazione non consentita"
    assert saved_region(seeded.session, campania) == before


def test_rf_ga_2_no_token_gives_401(client, campania):
    assert client.put(region_path(campania), json=NEW_PROFILE).status_code == 401
    assert client.post(credentials_path(campania)).status_code == 401

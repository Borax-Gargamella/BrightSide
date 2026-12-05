"""Part 1 of issue #13: registration and ISEE band endpoints on the seed data (SQLite)."""

import pytest

from models import Citizen
from seed import SEED_PASSWORD, seed_database

REGISTRATION = {
    "firstName": "Mario",
    "lastName": "Rossi",
    "email": "mario.rossi@example.com",
    "password": "Sole2026",
    "iseeBand": "UPPER_MIDDLE",
}


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def register(client, **changes):
    return client.post("/api/citizen/registration", json=REGISTRATION | changes)


def login(client, username, password):
    return client.post("/api/user/login", json={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_rf_gci_12_registered_citizen_can_log_in(client, seeded):
    response = register(client)

    assert response.status_code == 201
    citizen_id = response.get_json()["citizenId"]
    assert response.get_json() == {"citizenId": citizen_id}

    logged_in = login(client, "mario.rossi@example.com", "Sole2026")
    assert logged_in.status_code == 200
    assert logged_in.get_json()["role"] == "CITIZEN"
    assert logged_in.get_json()["userId"] == citizen_id
    me = client.get("/api/user/me", headers=bearer(logged_in.get_json()["token"]))
    assert me.get_json() == {
        "role": "CITIZEN",
        "userId": citizen_id,
        "firstName": "Mario",
        "lastName": "Rossi",
        "email": "mario.rossi@example.com",
        "iseeBand": "UPPER_MIDDLE",
    }


def test_rf_gci_12_isee_band_may_be_null_or_missing(client, seeded):
    without = dict(REGISTRATION)
    del without["iseeBand"]

    assert register(client, iseeBand=None).status_code == 201
    assert (
        client.post(
            "/api/citizen/registration", json=without | {"email": "anna@example.com"}
        ).status_code
        == 201
    )
    assert seeded.session.query(Citizen).filter_by(email="anna@example.com").one().isee_band is None


def test_rf_gci_12_invalid_fields_are_in_camel_case(client, seeded):
    response = register(client, firstName="", email="mario", password="corta", iseeBand="RICH")

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "Dati non validi, controllare i campi evidenziati",
        "fields": ["firstName", "email", "password", "iseeBand"],
    }


def test_rf_gci_12_empty_body_reports_every_required_field(client, seeded):
    response = client.post("/api/citizen/registration", data="not json")

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["firstName", "lastName", "email", "password"]


def test_rf_gci_12_duplicate_email_gives_409(client, seeded):
    response = register(client, email="giulia@example.com")

    assert response.status_code == 409
    assert response.get_json()["error"] == {
        "code": "CONFLICT",
        "message": "Indirizzo e-mail già registrato",
        "fields": ["email"],
    }


def test_rf_gci_12_email_of_a_municipality_account_gives_409(client, seeded):
    response = register(client, email="comune.cicciano@example.com")

    assert response.status_code == 409


def test_rf_gci_12_email_is_saved_in_lower_case_and_compared_in_any_case(client, seeded):
    assert register(client, email="Mario.Rossi@Example.com").status_code == 201

    again = register(client, email="mario.rossi@example.COM")

    assert again.status_code == 409
    assert again.get_json()["error"]["fields"] == ["email"]
    citizen = seeded.session.query(Citizen).filter_by(email="mario.rossi@example.com").one()
    assert citizen.credentials.username == "mario.rossi@example.com"
    assert login(client, "MARIO.ROSSI@example.com", "Sole2026").status_code == 200


def test_rf_gci_3_citizen_updates_the_isee_band(client, seeded):
    token = login(client, "giulia@example.com", SEED_PASSWORD).get_json()["token"]

    response = client.put(
        "/api/citizen/profile/isee-band", json={"iseeBand": "HIGH"}, headers=bearer(token)
    )

    assert response.status_code == 200
    assert response.get_json() == {"iseeBand": "HIGH"}
    assert client.get("/api/user/me", headers=bearer(token)).get_json()["iseeBand"] == "HIGH"
    cleared = client.put(
        "/api/citizen/profile/isee-band", json={"iseeBand": None}, headers=bearer(token)
    )
    assert cleared.get_json() == {"iseeBand": None}


def test_rf_gci_3_isee_band_outside_the_enum_gives_400(client, seeded):
    token = login(client, "giulia@example.com", SEED_PASSWORD).get_json()["token"]

    response = client.put(
        "/api/citizen/profile/isee-band", json={"iseeBand": "RICH"}, headers=bearer(token)
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["iseeBand"]


def test_rf_gci_3_isee_band_needs_a_citizen_token(client, seeded):
    token = login(client, "comune.cicciano@example.com", SEED_PASSWORD).get_json()["token"]

    no_token = client.put("/api/citizen/profile/isee-band", json={"iseeBand": "LOW"})
    other_role = client.put(
        "/api/citizen/profile/isee-band", json={"iseeBand": "LOW"}, headers=bearer(token)
    )

    assert no_token.status_code == 401
    assert other_role.status_code == 403


@pytest.mark.parametrize(
    "body",
    [
        {"json": {}},
        {"json": {"band": None}},
        {"data": "iseeBand=", "content_type": "text/plain"},
        {},
    ],
)
def test_rf_gci_3_body_without_isee_band_gives_400_and_keeps_the_band(client, seeded, body):
    token = login(client, "giulia@example.com", SEED_PASSWORD).get_json()["token"]
    giulia = seeded.session.query(Citizen).filter_by(email="giulia@example.com").one()
    band = giulia.isee_band

    response = client.put("/api/citizen/profile/isee-band", headers=bearer(token), **body)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["iseeBand"]
    seeded.session.expire_all()
    assert seeded.session.get(Citizen, giulia.id).isee_band is band

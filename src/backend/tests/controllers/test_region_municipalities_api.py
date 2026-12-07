"""Issue #37: municipality endpoints of the region (RF_GR_5) on the seed data (SQLite)."""

import logging
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash

from models import Credentials, Municipality, Region, Role
from seed import SEED_PASSWORD, seed_database

PATH = "/api/region/municipalities"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def login(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


@pytest.fixture
def campania(client, seeded):
    return login(client, "regione.campania@example.com")


def body(**changes):
    return {
        "name": "Pomigliano d'Arco",
        "province": "NA",
        "email": "comune.pomigliano@pec.it",
    } | changes


def test_rf_gr_5_create_municipality_returns_201_in_camel_case(client, seeded, campania):
    response = client.post(PATH, json=body(), headers=campania)

    assert response.status_code == 201
    result = response.get_json()
    assert set(result) == {"municipalityId", "username", "password", "message"}
    assert result["username"] == "comune.pomigliano@pec.it"
    assert result["message"] == "Comune registrato con successo"
    municipality = seeded.session.get(Municipality, result["municipalityId"])
    assert (municipality.name, municipality.province) == ("Pomigliano d'Arco", "NA")
    assert municipality.region.name == "Regione Campania"
    assert municipality.credentials.role is Role.MUNICIPALITY
    assert check_password_hash(municipality.credentials.password_hash, result["password"])


def test_rf_gr_5_the_new_municipality_can_log_in(client, campania):
    result = client.post(PATH, json=body(), headers=campania).get_json()

    response = client.post(
        "/api/user/login", json={"username": result["username"], "password": result["password"]}
    )

    assert response.status_code == 200
    assert response.get_json()["role"] == "MUNICIPALITY"
    assert response.get_json()["userId"] == result["municipalityId"]


def test_rf_gr_5_region_in_the_body_is_ignored(client, seeded, campania):
    result = client.post(PATH, json=body(regionId=999, region_id=999), headers=campania)

    municipality = seeded.session.get(Municipality, result.get_json()["municipalityId"])
    assert municipality.region_id == Region.query.one().id


def test_rf_gr_5_password_is_never_stored_or_logged(client, seeded, campania, caplog):
    caplog.set_level(logging.DEBUG)

    result = client.post(PATH, json=body(), headers=campania).get_json()

    password = result["password"]
    credentials = seeded.session.get(Municipality, result["municipalityId"]).credentials
    assert password not in credentials.password_hash
    assert password not in caplog.text
    listed = client.get(PATH, headers=campania).get_data(as_text=True)
    assert password not in listed
    assert credentials.password_hash not in listed


@pytest.mark.parametrize("name", ["Cicciano", "cicciano"])
def test_rf_gr_5_duplicate_municipality_gives_409(client, seeded, campania, name):
    municipalities = Municipality.query.count()

    response = client.post(PATH, json=body(name=name, province="NA"), headers=campania)

    assert response.status_code == 409
    assert response.get_json()["error"] == {
        "code": "CONFLICT",
        "message": "Comune già registrato nel sistema",
        "fields": ["name", "province"],
    }
    assert Municipality.query.count() == municipalities


def test_rf_gr_5_same_name_in_another_province_is_accepted(client, campania):
    response = client.post(PATH, json=body(name="Cicciano", province="SA"), headers=campania)

    assert response.status_code == 201


def test_rf_gr_5_wrong_province_gives_400(client, seeded, campania):
    municipalities = Municipality.query.count()

    response = client.post(PATH, json=body(province="RM"), headers=campania)

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "Selezionare la provincia",
        "fields": ["province"],
    }
    assert Municipality.query.count() == municipalities


def test_rf_gr_5_email_already_used_gives_409(client, campania):
    response = client.post(PATH, json=body(email="giulia@example.com"), headers=campania)

    assert response.status_code == 409
    assert response.get_json()["error"] == {
        "code": "CONFLICT",
        "message": "PEC già registrata nel sistema",
        "fields": ["email"],
    }


def test_rf_gr_5_unreachable_database_gives_503(client, seeded, campania):
    credentials = Credentials.query.count()
    unreachable = OperationalError("SELECT", {}, Exception("connection refused"))

    with patch.object(seeded.session, "scalar", side_effect=unreachable):
        response = client.post(PATH, json=body(), headers=campania)

    assert response.status_code == 503
    assert response.get_json()["error"] == {
        "code": "DATABASE_CONNECTION_ERROR",
        "message": "Impossibile connettersi al database, riprovare più tardi",
        "fields": [],
    }
    assert Credentials.query.count() == credentials


def test_rf_gr_5_empty_body_lists_every_field(client, campania):
    response = client.post(PATH, data="not json", headers=campania)

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["fields"] == ["name", "province", "email"]
    assert error["message"] == (
        "Compilare tutti i campi obbligatori: nome del Comune, provincia e PEC con «@» e dominio."
    )


def test_rf_gr_5_list_municipalities_in_camel_case(client, campania):
    response = client.get(PATH, headers=campania)

    assert response.status_code == 200
    listed = response.get_json()
    assert [{key: value for key, value in item.items() if key != "id"} for item in listed] == [
        {
            "name": "Battipaglia",
            "province": "SA",
            "email": "comune.battipaglia@example.com",
            "active": True,
        },
        {
            "name": "Cicciano",
            "province": "NA",
            "email": "comune.cicciano@example.com",
            "active": True,
        },
        {"name": "Nola", "province": "NA", "email": "comune.nola@example.com", "active": True},
        {
            "name": "Ottaviano",
            "province": "NA",
            "email": "comune.ottaviano@example.com",
            "active": True,
        },
    ]
    assert all(set(item) == {"id", "name", "province", "email", "active"} for item in listed)


def test_rf_gr_5_new_municipality_appears_in_the_list(client, campania):
    client.post(PATH, json=body(), headers=campania)

    names = [item["name"] for item in client.get(PATH, headers=campania).get_json()]

    assert "Pomigliano d'Arco" in names


@pytest.mark.parametrize(
    "username",
    [
        "comune.cicciano@example.com",
        "solesud@example.com",
        "giulia@example.com",
        "admin@example.com",
    ],
)
def test_rf_gr_5_only_the_region_may_use_the_endpoints(client, seeded, username):
    headers = login(client, username)

    assert client.post(PATH, json=body(), headers=headers).status_code == 403
    assert client.get(PATH, headers=headers).status_code == 403


def test_rf_gr_5_no_token_gives_401(client, seeded):
    assert client.post(PATH, json=body()).status_code == 401
    assert client.get(PATH).status_code == 401

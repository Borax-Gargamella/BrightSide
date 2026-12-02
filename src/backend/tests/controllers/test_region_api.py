"""Issue #35: installer endpoints of the region (UC_GR_4) on the seed data (SQLite)."""

import logging
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash

from models import Credentials, Installer, Region
from seed import SEED_PASSWORD, seed_database

PATH = "/api/region/installers"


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
        "companyName": "SoleSud Salerno S.r.l.",
        "vatNumber": "05218790652",
        "certifiedEmail": "solesud.salerno@pec.it",
        "contactPerson": "Vincenzo De Luca",
        "operatingArea": "Salerno",
    } | changes


def test_rf_gr_4_register_installer_returns_201_in_camel_case(client, seeded, campania):
    response = client.post(PATH, json=body(), headers=campania)

    assert response.status_code == 201
    result = response.get_json()
    assert set(result) == {"installerId", "username", "password", "message"}
    assert result["username"] == "solesud.salerno@pec.it"
    assert result["message"] == "Azienda registrata con successo"
    installer = seeded.session.get(Installer, result["installerId"])
    assert installer.region.name == "Regione Campania"
    assert installer.operating_area == "Salerno"
    assert check_password_hash(installer.credentials.password_hash, result["password"])


def test_rf_gr_4_the_new_installer_can_log_in(client, campania):
    result = client.post(PATH, json=body(), headers=campania).get_json()

    response = client.post(
        "/api/user/login", json={"username": result["username"], "password": result["password"]}
    )

    assert response.status_code == 200
    assert response.get_json()["role"] == "INSTALLER"
    assert response.get_json()["userId"] == result["installerId"]


def test_rf_gr_4_region_in_the_body_is_ignored(client, seeded, campania):
    result = client.post(PATH, json=body(regionId=999, region_id=999), headers=campania)

    installer = seeded.session.get(Installer, result.get_json()["installerId"])
    assert installer.region_id == Region.query.one().id


def test_rf_gr_4_password_is_never_stored_or_logged(client, seeded, campania, caplog):
    caplog.set_level(logging.DEBUG)

    result = client.post(PATH, json=body(), headers=campania).get_json()

    password = result["password"]
    credentials = seeded.session.get(Installer, result["installerId"]).credentials
    assert password not in credentials.password_hash
    assert password not in caplog.text
    listed = client.get(PATH, headers=campania).get_data(as_text=True)
    assert password not in listed
    assert credentials.password_hash not in listed


def test_tc_gr_4_7_invalid_fields_come_back_in_camel_case(client, seeded, campania):
    installers = Installer.query.count()

    response = client.post(PATH, json=body(certifiedEmail="solesud.pec.it"), headers=campania)

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "INVALID_DATA"
    assert error["fields"] == ["certifiedEmail"]
    assert Installer.query.count() == installers


def test_tc_gr_4_5_vat_number_already_registered_gives_400(client, campania):
    response = client.post(PATH, json=body(vatNumber="07345120631"), headers=campania)

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "Attenzione: Partita IVA già registrata nel sistema",
        "fields": ["vatNumber"],
    }


def test_rf_gr_4_pec_already_used_gives_409(client, campania):
    response = client.post(PATH, json=body(certifiedEmail="giulia@example.com"), headers=campania)

    assert response.status_code == 409
    assert response.get_json()["error"] == {
        "code": "CONFLICT",
        "message": "PEC aziendale già registrata nel sistema",
        "fields": ["certifiedEmail"],
    }


def test_tc_gr_4_10_unreachable_database_gives_503(client, seeded, campania):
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


def test_rf_gr_4_empty_body_lists_every_field(client, campania):
    response = client.post(PATH, data="not json", headers=campania)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == [
        "companyName",
        "vatNumber",
        "certifiedEmail",
        "contactPerson",
        "operatingArea",
    ]


def test_rf_gr_4_list_installers_in_camel_case(client, campania):
    response = client.get(PATH, headers=campania)

    assert response.status_code == 200
    assert response.get_json() == [
        {
            "id": response.get_json()[0]["id"],
            "companyName": "Fotovoltaica Vesuviana S.r.l.",
            "vatNumber": "07345120631",
            "certifiedEmail": "vesuviana@pec.example.com",
            "contactPerson": "Roberto",
            "operatingArea": "Napoli",
        },
        {
            "id": response.get_json()[1]["id"],
            "companyName": "SoleSud S.r.l.",
            "vatNumber": "01234567890",
            "certifiedEmail": "solesud@pec.example.com",
            "contactPerson": "Vincenzo",
            "operatingArea": "Campania",
        },
    ]


def test_rf_gr_4_new_installer_appears_in_the_list(client, campania):
    client.post(PATH, json=body(), headers=campania)

    names = [item["companyName"] for item in client.get(PATH, headers=campania).get_json()]

    assert "SoleSud Salerno S.r.l." in names


@pytest.mark.parametrize(
    "username",
    [
        "comune.cicciano@example.com",
        "solesud@example.com",
        "giulia@example.com",
        "admin@example.com",
    ],
)
def test_rf_gr_4_only_the_region_may_use_the_endpoints(client, seeded, username):
    headers = login(client, username)

    assert client.post(PATH, json=body(), headers=headers).status_code == 403
    assert client.get(PATH, headers=headers).status_code == 403


def test_rf_gr_4_no_token_gives_401(client, seeded):
    assert client.post(PATH, json=body()).status_code == 401
    assert client.get(PATH).status_code == 401

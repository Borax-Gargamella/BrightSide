"""Issue #39, part 1: campaign endpoints of the citizen (RF_GCI_4), on the seed data (SQLite).

The date of today is fixed at 3 December 2026.
"""

import datetime

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from models import Campaign
from seed import SEED_PASSWORD, seed_database
from services.citizen.citizen_controller import CitizenController
from services.user.user_controller import UserController

TODAY = datetime.date(2026, 12, 3)


@pytest.fixture
def seeded(database, mocker):
    seed_database()
    mocker.patch(
        "controllers.citizen_api.citizen_controller",
        lambda: CitizenController(CitizenDAO(), UserController(UserDAO()), clock=lambda: TODAY),
    )
    return database


def token_of(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def campaign_id(database, name):
    return database.session.query(Campaign).filter_by(name=name).one().id


def test_rf_gci_4_list_campaigns_in_camel_case(client, seeded):
    response = client.get("/api/citizen/campaigns", headers=token_of(client, "giulia@example.com"))

    assert response.status_code == 200
    [campaign] = response.get_json()
    assert campaign["name"] == "Cicciano Solare"
    assert {key: campaign[key] for key in campaign if key != "packages"} == {
        "id": campaign_id(seeded, "Cicciano Solare"),
        "name": "Cicciano Solare",
        "municipalityId": campaign["municipalityId"],
        "municipality": "Cicciano",
        "province": "NA",
        "openingDate": "2026-11-01",
        "closingDate": "2027-01-31",
        "minEnrollments": 50,
        "enrollmentCount": 10,
        "status": "OPEN",
    }
    assert [package["name"] for package in campaign["packages"]] == [
        "Solo impianto",
        "Impianto + batteria",
    ]
    assert set(campaign["packages"][0]) == {"id", "name", "description"}


def test_rf_gci_4_get_campaign(client, seeded):
    headers = token_of(client, "giulia@example.com")
    cicciano = campaign_id(seeded, "Cicciano Solare")

    response = client.get(f"/api/citizen/campaigns/{cicciano}", headers=headers)

    assert response.status_code == 200
    assert (
        response.get_json() == client.get("/api/citizen/campaigns", headers=headers).get_json()[0]
    )


def test_rf_gci_4_campaign_of_another_municipality_gives_403(client, seeded):
    ottaviano = campaign_id(seeded, "Ottaviano Solare 2027")

    response = client.get(
        f"/api/citizen/campaigns/{ottaviano}", headers=token_of(client, "giulia@example.com")
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == {
        "code": "FORBIDDEN",
        "message": "Campagna non disponibile nei tuoi Comuni",
        "fields": [],
    }


@pytest.mark.parametrize("path", ["/api/citizen/campaigns", "/api/citizen/campaigns/1"])
def test_rf_gci_4_only_citizens_may_read_the_campaigns(client, seeded, path):
    assert client.get(path).status_code == 401
    for username in ("comune.cicciano@example.com", "solesud@example.com", "admin@example.com"):
        assert client.get(path, headers=token_of(client, username)).status_code == 403

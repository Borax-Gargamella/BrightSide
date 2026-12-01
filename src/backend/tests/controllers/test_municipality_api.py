"""Issue #14: campaign endpoints of the municipality on the seed data (SQLite).

The date of today is fixed at 26/11/2026, as in the test plan, by replacing the factory of
the controller.
"""

import datetime

import pytest

from controllers import municipality_api
from models import Campaign, CampaignStatus, Municipality, Package
from seed import SEED_PASSWORD, seed_database
from services.municipality.municipality_controller import MunicipalityController

TODAY = datetime.date(2026, 11, 26)


@pytest.fixture
def seeded(database, monkeypatch):
    seed_database()
    monkeypatch.setattr(
        municipality_api,
        "municipality_controller",
        lambda: MunicipalityController.default(clock=lambda: TODAY),
    )
    return database


def login(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


@pytest.fixture
def cicciano(client, seeded):
    return login(client, "comune.cicciano@example.com")


def package_ids(*names):
    return [Package.query.filter_by(name=name).one().id for name in names]


def body(**changes):
    return {
        "name": "Cicciano Solare 2027",
        "openingDate": "2027-01-10",
        "closingDate": "2027-02-28",
        "minEnrollments": 40,
        "packageIds": package_ids("Solo impianto"),
    } | changes


def test_packages_are_listed_with_their_ids(client, cicciano):
    response = client.get("/api/municipality/packages", headers=cicciano)

    assert response.status_code == 200
    packages = response.get_json()
    assert [package["name"] for package in packages] == ["Solo impianto", "Impianto + batteria"]
    assert set(packages[0]) == {"id", "name", "description"}


def test_create_campaign_returns_201_in_camel_case(client, database, cicciano):
    response = client.post("/api/municipality/campaigns", json=body(), headers=cicciano)

    assert response.status_code == 201
    result = response.get_json()
    assert result == {
        "campaignId": result["campaignId"],
        "status": "SCHEDULED",
        "message": "Campagna creata con successo",
    }
    campaign = database.session.get(Campaign, result["campaignId"])
    assert campaign.municipality.name == "Cicciano"


def test_municipality_in_the_body_is_ignored(client, database, cicciano):
    ottaviano = Municipality.query.filter_by(name="Ottaviano").one()

    response = client.post(
        "/api/municipality/campaigns",
        json=body(municipalityId=ottaviano.id, municipality_id=ottaviano.id),
        headers=cicciano,
    )

    campaign = database.session.get(Campaign, response.get_json()["campaignId"])
    assert campaign.municipality.name == "Cicciano"


def test_invalid_fields_are_returned_in_camel_case(client, cicciano):
    response = client.post(
        "/api/municipality/campaigns",
        json=body(openingDate=None, minEnrollments=0, packageIds=[]),
        headers=cicciano,
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": (
            "Compilare tutti i campi obbligatori, inserire una soglia > 0 "
            "e selezionare almeno un pacchetto."
        ),
        "fields": ["openingDate", "minEnrollments", "packageIds"],
    }


def test_inconsistent_dates_highlight_both_dates(client, cicciano):
    response = client.post(
        "/api/municipality/campaigns",
        json=body(openingDate="2027-01-10", closingDate="2027-01-09"),
        headers=cicciano,
    )

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "INCONSISTENT_DATES"
    assert response.get_json()["error"]["fields"] == ["openingDate", "closingDate"]


def test_non_json_body_is_invalid_data(client, cicciano):
    response = client.post("/api/municipality/campaigns", data="not json", headers=cicciano)

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "INVALID_DATA"


def test_campaigns_lists_only_the_municipality_campaigns(client, cicciano):
    client.post("/api/municipality/campaigns", json=body(), headers=cicciano)

    response = client.get("/api/municipality/campaigns", headers=cicciano)

    assert response.status_code == 200
    campaigns = response.get_json()
    assert [campaign["name"] for campaign in campaigns] == [
        "Cicciano Solare 2027",
        "Cicciano Solare",
    ]
    assert campaigns[1] == {
        "id": campaigns[1]["id"],
        "name": "Cicciano Solare",
        "openingDate": "2026-11-01",
        "closingDate": "2027-01-31",
        "minEnrollments": 50,
        "status": "OPEN",
        "packages": ["Solo impianto", "Impianto + batteria"],
    }


def test_campaigns_get_their_status_brought_up_to_date(client, seeded, monkeypatch):
    headers = login(client, "comune.cicciano@example.com")
    client.post("/api/municipality/campaigns", json=body(), headers=headers)
    monkeypatch.setattr(
        municipality_api,
        "municipality_controller",
        lambda: MunicipalityController.default(clock=lambda: datetime.date(2027, 2, 1)),
    )

    campaigns = client.get("/api/municipality/campaigns", headers=headers).get_json()

    assert [campaign["status"] for campaign in campaigns] == ["OPEN", "CLOSED"]
    assert Campaign.query.filter_by(name="Cicciano Solare").one().status is (CampaignStatus.CLOSED)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/municipality/packages"),
        ("post", "/api/municipality/campaigns"),
        ("get", "/api/municipality/campaigns"),
    ],
)
def test_endpoints_need_a_municipality_token(client, seeded, method, path):
    anonymous = getattr(client, method)(path, json={})
    citizen = getattr(client, method)(path, json={}, headers=login(client, "giulia@example.com"))

    assert anonymous.status_code == 401
    assert citizen.status_code == 403

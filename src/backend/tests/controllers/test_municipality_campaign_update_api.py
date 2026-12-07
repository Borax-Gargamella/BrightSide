"""Issue #75: `PUT /api/municipality/campaigns/<id>` (RF_GCO_2) on the seed data (SQLite).

"Nola Energia 2027" of Nola is scheduled, "Cicciano Solare" of Cicciano is open. The date of
today is fixed at 2 December 2026 by replacing the factory of the controller.
"""

import datetime

import pytest

from controllers import municipality_api
from dao.municipality_dao_interface import CAMPAIGN_NOT_EDITABLE_MESSAGE
from models import Campaign, CampaignStatus, Package
from seed import SEED_PASSWORD, seed_database
from services.municipality.campaign_validator import CLOSING_BEFORE_OPENING_MESSAGE
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_OWNED_MESSAGE,
    CLOSING_BEFORE_TODAY_MESSAGE,
    UPDATED_MESSAGE,
    MunicipalityController,
)

TODAY = datetime.date(2026, 12, 2)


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


def _campaign(database, name):
    database.session.expire_all()
    return database.session.query(Campaign).filter_by(name=name).one()


def _url(database, name):
    return f"/api/municipality/campaigns/{_campaign(database, name).id}"


def _package_id(name):
    return Package.query.filter_by(name=name).one().id


def _body(**changes):
    return {
        "name": "Nola Sole 2027",
        "openingDate": "2027-04-01",
        "closingDate": "2027-05-31",
        "minEnrollments": 70,
        "packageIds": [_package_id("Impianto + batteria")],
    } | changes


def test_rf_gco_2_api_update_campaign_has_the_shape_of_the_list(client, seeded):
    nola = login(client, "comune.nola@example.com")

    response = client.put(_url(seeded, "Nola Energia 2027"), json=_body(), headers=nola)

    assert response.status_code == 200
    result = response.get_json()
    listed = client.get("/api/municipality/campaigns", headers=nola).get_json()
    item = next(campaign for campaign in listed if campaign["id"] == result["id"])
    assert result == item | {"message": UPDATED_MESSAGE}
    assert item == {
        "id": result["id"],
        "name": "Nola Sole 2027",
        "openingDate": "2027-04-01",
        "closingDate": "2027-05-31",
        "minEnrollments": 70,
        "status": "SCHEDULED",
        "packages": ["Impianto + batteria"],
    }


def test_rf_gco_2_api_open_campaign_changes_only_the_closing_date(client, seeded):
    cicciano = login(client, "comune.cicciano@example.com")

    response = client.put(
        _url(seeded, "Cicciano Solare"),
        json=_body(closingDate="2027-02-28"),
        headers=cicciano,
    )

    assert response.status_code == 200
    result = response.get_json()
    assert (result["name"], result["openingDate"], result["closingDate"]) == (
        "Cicciano Solare",
        "2026-11-01",
        "2027-02-28",
    )
    assert result["minEnrollments"] == 50


@pytest.mark.parametrize(
    ("campaign", "username", "changes", "message", "fields"),
    [
        (
            "Nola Energia 2027",
            "comune.nola@example.com",
            {"closingDate": "2027-03-31"},
            CLOSING_BEFORE_OPENING_MESSAGE,
            ["openingDate", "closingDate"],
        ),
        (
            "Cicciano Solare",
            "comune.cicciano@example.com",
            {"closingDate": "2026-12-01"},
            CLOSING_BEFORE_TODAY_MESSAGE,
            ["closingDate"],
        ),
    ],
    ids=["scheduled", "open"],
)
def test_rf_gco_2_api_inconsistent_dates_give_400_in_camel_case(
    client, seeded, campaign, username, changes, message, fields
):
    response = client.put(
        _url(seeded, campaign), json=_body(**changes), headers=login(client, username)
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": {"code": "INCONSISTENT_DATES", "message": message, "fields": fields}
    }


@pytest.mark.parametrize("status", [CampaignStatus.CLOSED, CampaignStatus.CANCELLED])
def test_rf_gco_2_api_closed_campaign_gives_409(client, seeded, status):
    _campaign(seeded, "Cicciano Solare").status = status
    seeded.session.commit()

    response = client.put(
        _url(seeded, "Cicciano Solare"),
        json=_body(closingDate="2027-02-28"),
        headers=login(client, "comune.cicciano@example.com"),
    )

    assert response.status_code == 409
    assert response.get_json() == {
        "error": {"code": "CONFLICT", "message": CAMPAIGN_NOT_EDITABLE_MESSAGE, "fields": []}
    }


@pytest.mark.parametrize("target", ["foreign", "unknown"])
def test_rf_gco_2_api_foreign_or_unknown_campaign_gives_403(client, seeded, target):
    url = (
        _url(seeded, "Cicciano Solare")
        if target == "foreign"
        else "/api/municipality/campaigns/999999"
    )

    response = client.put(
        url,
        json=_body(closingDate="2027-02-28"),
        headers=login(client, "comune.ottaviano@example.com"),
    )

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {"code": "FORBIDDEN", "message": CAMPAIGN_NOT_OWNED_MESSAGE, "fields": []}
    }
    assert _campaign(seeded, "Cicciano Solare").closing_date == datetime.date(2027, 1, 31)


def test_rf_gco_2_api_municipality_comes_from_the_token(client, seeded):
    cicciano = _campaign(seeded, "Cicciano Solare")

    response = client.put(
        _url(seeded, "Nola Energia 2027"),
        json=_body(municipalityId=cicciano.municipality_id, municipality_id=1),
        headers=login(client, "comune.nola@example.com"),
    )

    assert response.status_code == 200
    campaign = _campaign(seeded, "Nola Sole 2027")
    assert campaign.municipality.name == "Nola"

"""Issue #45: endpoints of the installer for campaigns and lots (UC_GI_1) on the seed data."""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from models import Campaign
from seed import SEED_PASSWORD, seed_database
from services.installer.installer_controller import InstallerController

PATH = "/api/installer/campaigns"
VESUVIANA = "vesuviana@example.com"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture(autouse=True)
def today():
    """Fix the date of today at 2 December 2026, as in the test plan."""
    with patch(
        "controllers.installer_api.installer_controller",
        lambda: InstallerController.default(lambda: datetime.date(2026, 12, 2)),
    ):
        yield


def login(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


@pytest.fixture
def vesuviana(client, seeded):
    return login(client, VESUVIANA)


def campaign_id(name):
    return Campaign.query.filter_by(name=name).one().id


def test_rf_gi_1_campaigns_in_camel_case(client, vesuviana):
    response = client.get(PATH, query_string={"geoFilter": "Ottaviano"}, headers=vesuviana)

    assert response.status_code == 200
    assert response.get_json() == [
        {
            "id": campaign_id("Ottaviano Solare 2027"),
            "name": "Ottaviano Solare 2027",
            "municipality": "Ottaviano",
            "province": "NA",
            "closingDate": "2027-03-31",
            "status": "OPEN",
            "lotCount": 3,
        }
    ]


def test_rf_gi_1_no_filter_parameter_is_the_whole_area(client, vesuviana):
    response = client.get(PATH, headers=vesuviana)

    assert [campaign["name"] for campaign in response.get_json()] == [
        "Cicciano Solare",
        "Ottaviano Solare 2027",
    ]


def test_rf_gi_1_invalid_filter_is_400_on_geo_filter(client, vesuviana):
    response = client.get(PATH, query_string={"geoFilter": "Napolii"}, headers=vesuviana)

    assert response.status_code == 400
    body = response.get_json()["error"]
    assert body["code"] == "INVALID_DATA"
    assert body["fields"] == ["geoFilter"]
    assert "«Napolii»" in body["message"]


def test_rf_gi_1_lots_in_camel_case(client, vesuviana):
    response = client.get(f"{PATH}/{campaign_id('Ottaviano Solare 2027')}/lots", headers=vesuviana)

    assert response.status_code == 200
    body = response.get_json()
    assert body["campaign"]["closingDate"] == "2027-03-31"
    lot_2 = body["lots"][1]
    assert set(lot_2) == {
        "id",
        "name",
        "memberCount",
        "totalPowerKwp",
        "latitude",
        "longitude",
        "status",
        "offersClosingDate",
        "packages",
    }
    assert lot_2["memberCount"] == 12
    assert lot_2["packages"] == [
        {"name": "Solo impianto", "count": 5},
        {"name": "Impianto + batteria", "count": 7},
    ]


def test_rf_gi_1_lots_outside_the_area_are_403(client, vesuviana):
    response = client.get(f"{PATH}/{campaign_id('Battipaglia Sole')}/lots", headers=vesuviana)

    assert response.status_code == 403
    assert (
        response.get_json()["error"]["message"]
        == "Campagna non disponibile nella tua area operativa"
    )


def test_rf_gi_1_database_unreachable_is_503(client, seeded, vesuviana):
    lost = OperationalError("SELECT", {}, Exception("connection refused"))

    with patch.object(seeded.session, "scalars", side_effect=lost):
        response = client.get(PATH, headers=vesuviana)

    assert response.status_code == 503
    assert response.get_json()["error"]["message"] == (
        "Impossibile connettersi al database, riprovare più tardi"
    )


@pytest.mark.parametrize(
    "username", ["comune.ottaviano@example.com", "regione.campania@example.com"]
)
def test_rf_gi_1_only_installers_reach_the_endpoints(client, seeded, username):
    headers = login(client, username)

    assert client.get(PATH, headers=headers).status_code == 403
    lots = f"{PATH}/{campaign_id('Cicciano Solare')}/lots"
    assert client.get(lots, headers=headers).status_code == 403


def test_rf_gi_1_endpoints_need_a_token(client, seeded):
    assert client.get(PATH).status_code == 401
    assert client.get(f"{PATH}/1/lots").status_code == 401


def test_rf_gi_1_profile_gives_the_operating_area(client, vesuviana):
    response = client.get("/api/installer/profile", headers=vesuviana)

    assert response.status_code == 200
    assert response.get_json() == {
        "companyName": "Fotovoltaica Vesuviana S.r.l.",
        "operatingArea": "Napoli",
    }


def test_rf_gi_1_saviano_is_a_valid_filter(client, vesuviana):
    response = client.get(PATH, query_string={"geoFilter": "Saviano"}, headers=vesuviana)

    assert response.status_code == 200
    assert response.get_json() == []


def test_rf_gi_1_lots_of_a_scheduled_campaign_are_403(client, vesuviana):
    response = client.get(f"{PATH}/{campaign_id('Nola Energia 2027')}/lots", headers=vesuviana)

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == (
        "Campagna non disponibile: non è aperta, tornare all'elenco"
    )

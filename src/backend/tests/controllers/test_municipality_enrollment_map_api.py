"""Issue #43: `GET /api/municipality/campaigns/<id>/map` (RF_GCO_4) on the seed data.

"Cicciano Solare" (Cicciano) has ten enrollments with an energy sheet and coordinates, the
latest Giulia Esposito's; "Ottaviano Solare 2027" (Ottaviano) 26 without an energy sheet.
"""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from models import Campaign, Property
from seed import SEED_PASSWORD, seed_database

POINT_KEYS = {"latitude", "longitude", "package", "status"}
GIULIA_ADDRESS = "Via Roma 10, 80033 Cicciano (NA)"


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
def cicciano(client, seeded):
    return login(client, "comune.cicciano@example.com")


def url(name):
    campaign_id = Campaign.query.filter_by(name=name).one().id
    return f"/api/municipality/campaigns/{campaign_id}/map"


def test_rf_gco_4_api_map_points_in_camel_case(client, seeded, cicciano):
    response = client.get(url("Cicciano Solare"), headers=cicciano)

    assert response.status_code == 200
    body = response.get_json()
    assert set(body) == {"points", "withoutLocation"}
    assert type(body["withoutLocation"]) is int
    assert body["withoutLocation"] == 0
    assert [set(point) for point in body["points"]] == [POINT_KEYS] * 10
    assert body["points"][0] == {
        "latitude": 40.9622,
        "longitude": 14.5378,
        "package": "Impianto + batteria",
        "status": "ACTIVE",
    }


def test_rf_gco_4_api_map_skips_property_without_coordinates(client, seeded, cicciano):
    home = seeded.session.query(Property).filter_by(address=GIULIA_ADDRESS).one()
    home.latitude = None
    seeded.session.commit()

    response = client.get(url("Cicciano Solare"), headers=cicciano)

    assert response.status_code == 200
    body = response.get_json()
    assert len(body["points"]) == 9
    assert body["withoutLocation"] == 1
    assert {point["latitude"] for point in body["points"]}.isdisjoint({None, 40.9622})


def test_rf_gco_4_api_map_enrollments_without_energy_sheet(client, seeded):
    headers = login(client, "comune.ottaviano@example.com")

    response = client.get(url("Ottaviano Solare 2027"), headers=headers)

    assert response.status_code == 200
    assert response.get_json() == {"points": [], "withoutLocation": 26}


def test_rf_gco_4_api_map_campaign_of_another_municipality_gives_403(client, cicciano):
    response = client.get(url("Ottaviano Solare 2027"), headers=cicciano)

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {
            "code": "FORBIDDEN",
            "message": "Campagna non disponibile per il tuo Comune",
            "fields": [],
        }
    }


def test_rf_gco_4_api_map_unknown_campaign_gives_403(client, cicciano):
    response = client.get("/api/municipality/campaigns/999999/map", headers=cicciano)

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Campagna non disponibile per il tuo Comune"


def test_rf_gco_4_api_map_citizen_token_gives_403(client, seeded):
    headers = login(client, "giulia@example.com")

    response = client.get(url("Cicciano Solare"), headers=headers)

    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "FORBIDDEN"


def test_rf_gco_4_api_map_no_personal_identifiers(client, cicciano):
    response = client.get(url("Cicciano Solare"), headers=cicciano)

    text = response.get_data(as_text=True)
    for identifier in ("Giulia", "Esposito", "giulia@example.com", "Via Roma", "LOWER_MIDDLE"):
        assert identifier not in text


def test_rf_gco_4_api_map_database_error_gives_503(client, seeded, cicciano):
    path = url("Cicciano Solare")
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))

    with patch.object(seeded.session, "scalars", side_effect=error):
        response = client.get(path, headers=cicciano)

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "DATABASE_CONNECTION_ERROR"

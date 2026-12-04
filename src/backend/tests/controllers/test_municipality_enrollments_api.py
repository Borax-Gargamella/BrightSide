"""Issue #40: `GET /api/municipality/campaigns/<id>/enrollments` (RF_GCO_4) on the seed data.

"Cicciano Solare" (Cicciano) has ten enrollments with an energy sheet, the latest Giulia
Esposito's (nine added by issue #46);
"Ottaviano Solare 2027" (Ottaviano) 26 without; "Battipaglia Sole" (Battipaglia) none.
"""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from models import Campaign, Enrollment
from seed import SEED_PASSWORD, seed_database

KEYS = {"enrollmentDate", "status", "package", "address", "iseeBand"}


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
    return f"/api/municipality/campaigns/{campaign_id}/enrollments"


def _expected_order(database, name):
    """Return `(date, package, address)` of every enrollment of the campaign, read from the
    database and sorted as the DAO query sorts them: `enrollment_date`, then id, both
    descending ("latest first")."""
    campaign_id = database.session.query(Campaign).filter_by(name=name).one().id
    rows = database.session.query(Enrollment).filter_by(campaign_id=campaign_id).all()
    rows.sort(key=lambda row: (row.enrollment_date, row.id), reverse=True)
    return [
        (row.enrollment_date.isoformat(), row.package.name, row.energy_sheet.property.address)
        for row in rows
    ]


def test_rf_gco_4_api_lists_enrollments_in_camel_case(client, seeded, cicciano):
    response = client.get(url("Cicciano Solare"), headers=cicciano)

    assert response.status_code == 200
    enrollments = response.get_json()
    assert len(enrollments) == 10
    assert enrollments[0] == {
        "enrollmentDate": "2026-11-21",
        "status": "ACTIVE",
        "package": "Impianto + batteria",
        "address": "Via Roma 10, 80033 Cicciano (NA)",
        "iseeBand": "LOWER_MIDDLE",
    }
    assert [
        (item["enrollmentDate"], item["package"], item["address"]) for item in enrollments
    ] == _expected_order(seeded, "Cicciano Solare")


def test_rf_gco_4_api_enrollments_without_energy_sheet(client, seeded):
    headers = login(client, "comune.ottaviano@example.com")

    response = client.get(url("Ottaviano Solare 2027"), headers=headers)

    assert response.status_code == 200
    enrollments = response.get_json()
    assert len(enrollments) == 26
    assert {item["address"] for item in enrollments} == {""}
    assert {item["iseeBand"] for item in enrollments} == {None}


def test_rf_gco_4_api_empty_campaign_gives_empty_list(client, seeded):
    headers = login(client, "comune.battipaglia@example.com")

    response = client.get(url("Battipaglia Sole"), headers=headers)

    assert response.status_code == 200
    assert response.get_json() == []


def test_rf_gco_4_api_campaign_of_another_municipality_gives_403(client, cicciano):
    response = client.get(url("Ottaviano Solare 2027"), headers=cicciano)

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {
            "code": "FORBIDDEN",
            "message": "Campagna non disponibile per il tuo Comune",
            "fields": [],
        }
    }


def test_rf_gco_4_api_unknown_campaign_gives_403(client, cicciano):
    response = client.get("/api/municipality/campaigns/999999/enrollments", headers=cicciano)

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Campagna non disponibile per il tuo Comune"


def test_rf_gco_4_api_no_personal_identifiers(client, cicciano):
    response = client.get(url("Cicciano Solare"), headers=cicciano)

    enrollments = response.get_json()
    assert [set(item) for item in enrollments] == [KEYS] * 10
    for identifier in ("Giulia", "Esposito", "giulia@example.com"):
        assert identifier not in response.get_data(as_text=True)


def test_rf_gco_4_api_citizen_token_gives_403(client, seeded):
    headers = login(client, "giulia@example.com")

    response = client.get(url("Cicciano Solare"), headers=headers)

    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "FORBIDDEN"


def test_rf_gco_4_api_database_error_gives_503(client, seeded, cicciano):
    path = url("Cicciano Solare")
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))

    with patch.object(seeded.session, "scalars", side_effect=error):
        response = client.get(path, headers=cicciano)

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "DATABASE_CONNECTION_ERROR"

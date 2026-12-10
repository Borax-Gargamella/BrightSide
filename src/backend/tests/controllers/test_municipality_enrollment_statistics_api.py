"""Issue #41: `GET /api/municipality/campaigns/<id>/statistics` (RF_GCO_4) on the seed data.

"Ottaviano Solare 2027" (Ottaviano) has 26 active enrollments, 17 with "Solo impianto" and 9
with "Impianto + batteria"; "Battipaglia Sole" (Battipaglia) admits only "Solo impianto" and
has no enrollments; "Cicciano Solare" belongs to Cicciano.
"""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from models import Campaign, Enrollment, Package
from models.enrollment import EnrollmentStatus
from seed import SEED_PASSWORD, seed_database

SOLO = "Solo impianto"
BATTERY = "Impianto + batteria"
OTTAVIANO = "Ottaviano Solare 2027"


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
def ottaviano(client, seeded):
    return login(client, "comune.ottaviano@example.com")


def url(name):
    campaign_id = Campaign.query.filter_by(name=name).one().id
    return f"/api/municipality/campaigns/{campaign_id}/statistics"


def _withdraw_one(database, package_name):
    """Withdraw one active enrollment of "Ottaviano Solare 2027" with the package."""
    enrollment = (
        database.session.query(Enrollment)
        .join(Enrollment.campaign)
        .join(Enrollment.package)
        .filter(Campaign.name == OTTAVIANO, Package.name == package_name)
        .filter(Enrollment.status == EnrollmentStatus.ACTIVE)
        .first()
    )
    enrollment.status = EnrollmentStatus.WITHDRAWN
    database.session.commit()


def test_rf_gco_4_api_statistics_in_camel_case(client, seeded, ottaviano):
    response = client.get(url(OTTAVIANO), headers=ottaviano)

    assert response.status_code == 200
    assert response.get_json() == {
        "byStatus": {"ACTIVE": 26, "WITHDRAWN": 0},
        "byPackage": {SOLO: 17, BATTERY: 9},
        "lowIseeShare": 0.0,
        "activeEnrollments": 26,
        "minEnrollments": 30,
        "thresholdReached": False,
    }


def test_rf_gco_4_api_statistics_no_enrollments(client, seeded):
    headers = login(client, "comune.battipaglia@example.com")

    response = client.get(url("Battipaglia Sole"), headers=headers)

    assert response.status_code == 200
    assert response.get_json() == {
        "byStatus": {"ACTIVE": 0, "WITHDRAWN": 0},
        "byPackage": {SOLO: 0},
        "lowIseeShare": 0.0,
        "activeEnrollments": 0,
        "minEnrollments": 25,
        "thresholdReached": False,
    }


def test_rf_gco_4_api_statistics_several_statuses_and_packages(client, seeded, ottaviano):
    _withdraw_one(seeded, SOLO)
    _withdraw_one(seeded, BATTERY)

    response = client.get(url(OTTAVIANO), headers=ottaviano)

    assert response.status_code == 200
    assert response.get_json() == {
        "byStatus": {"ACTIVE": 24, "WITHDRAWN": 2},
        "byPackage": {SOLO: 16, BATTERY: 8},
        "lowIseeShare": 0.0,
        "activeEnrollments": 24,
        "minEnrollments": 30,
        "thresholdReached": False,
    }


def test_rf_gco_4_api_statistics_package_names_kept_intact(client, seeded, ottaviano):
    package = seeded.session.query(Package).filter_by(name=SOLO).one()
    package.name = "lot_id"
    seeded.session.commit()

    response = client.get(url(OTTAVIANO), headers=ottaviano)

    assert response.status_code == 200
    assert response.get_json()["byPackage"] == {"lot_id": 17, BATTERY: 9}


def test_rf_gco_4_api_statistics_without_token_gives_401(client, seeded):
    response = client.get(url(OTTAVIANO))

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "UNAUTHORIZED"


def test_rf_gco_4_api_statistics_citizen_token_gives_403(client, seeded):
    headers = login(client, "giulia@example.com")

    response = client.get(url(OTTAVIANO), headers=headers)

    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "FORBIDDEN"


def test_rf_gco_4_api_statistics_campaign_of_another_municipality_gives_403(
    client, seeded, ottaviano
):
    response = client.get(url("Cicciano Solare"), headers=ottaviano)

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {
            "code": "FORBIDDEN",
            "message": "Campagna non disponibile per il tuo Comune",
            "fields": [],
        }
    }


def test_rf_gco_4_api_statistics_unknown_campaign_gives_403(client, ottaviano):
    response = client.get("/api/municipality/campaigns/999999/statistics", headers=ottaviano)

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Campagna non disponibile per il tuo Comune"


def test_rf_gco_4_api_statistics_database_error_gives_503(client, seeded, ottaviano):
    path = url(OTTAVIANO)
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))

    with patch.object(seeded.session, "scalars", side_effect=error):
        response = client.get(path, headers=ottaviano)

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "DATABASE_CONNECTION_ERROR"

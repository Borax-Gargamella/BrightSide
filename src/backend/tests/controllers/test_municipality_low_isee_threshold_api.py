"""Issue #42: low-ISEE share and threshold of `GET /api/municipality/campaigns/<id>/statistics`.

On the seed data: "Ottaviano Solare 2027" (Ottaviano) has 26 active enrollments, of citizens
without an ISEE band, and asks for at least 30; "Battipaglia Sole" (Battipaglia) asks for 25
and has no enrollments.
"""

import pytest

from models import Campaign, Citizen, Enrollment
from models.citizen import IseeBand
from seed import SEED_PASSWORD, seed_database

OTTAVIANO = "Ottaviano Solare 2027"
NEW_KEYS = ("lowIseeShare", "activeEnrollments", "minEnrollments", "thresholdReached")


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


def test_rf_gco_4_api_statistics_low_isee_and_threshold_keys(client, seeded, ottaviano):
    response = client.get(url(OTTAVIANO), headers=ottaviano)

    assert response.status_code == 200
    body = response.get_json()
    assert {key: body[key] for key in NEW_KEYS} == {
        "lowIseeShare": 0.0,
        "activeEnrollments": 26,
        "minEnrollments": 30,
        "thresholdReached": False,
    }
    assert set(body) == {"byStatus", "byPackage", *NEW_KEYS}


def test_rf_gco_4_api_statistics_low_isee_and_threshold_types(client, seeded, ottaviano):
    body = client.get(url(OTTAVIANO), headers=ottaviano).get_json()

    assert isinstance(body["lowIseeShare"], (int, float))
    assert not isinstance(body["lowIseeShare"], bool)
    for key in ("activeEnrollments", "minEnrollments"):
        assert isinstance(body[key], int)
        assert not isinstance(body[key], bool)
    assert isinstance(body["thresholdReached"], bool)


def test_rf_gco_4_api_statistics_no_enrollments_share_and_threshold(client, seeded):
    headers = login(client, "comune.battipaglia@example.com")

    body = client.get(url("Battipaglia Sole"), headers=headers).get_json()

    assert isinstance(body["lowIseeShare"], float)
    assert {key: body[key] for key in NEW_KEYS} == {
        "lowIseeShare": 0.0,
        "activeEnrollments": 0,
        "minEnrollments": 25,
        "thresholdReached": False,
    }


def test_rf_gco_4_api_statistics_half_low_isee(client, seeded, ottaviano):
    citizens = (
        seeded.session.query(Citizen)
        .join(Enrollment, Enrollment.citizen_id == Citizen.id)
        .join(Enrollment.campaign)
        .filter(Campaign.name == OTTAVIANO)
        .order_by(Citizen.id)
        .all()
    )
    for item in citizens[:13]:
        item.isee_band = IseeBand.LOW
    seeded.session.commit()

    body = client.get(url(OTTAVIANO), headers=ottaviano).get_json()

    assert body["lowIseeShare"] == 0.5
    assert body["activeEnrollments"] == 26

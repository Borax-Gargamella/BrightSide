"""Issue #74: the region disables and enables a municipality, keeping its campaigns (RF_GR_3)."""

import pytest

from models import Campaign, Credentials, Enrollment, Lot, Municipality, Region, Role
from seed import SEED_PASSWORD, seed_database

OTTAVIANO_EMAIL = "comune.ottaviano@example.com"
OTTAVIANO_CAMPAIGN = "Ottaviano Solare 2027"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def login_response(client, username, password=SEED_PASSWORD):
    return client.post("/api/user/login", json={"username": username, "password": password})


def login(client, username):
    token = login_response(client, username).get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def campania(client, seeded):
    return login(client, "regione.campania@example.com")


@pytest.fixture
def ottaviano(seeded) -> int:
    return Municipality.query.filter_by(email=OTTAVIANO_EMAIL).one().id


def path(municipality_id, action):
    return f"/api/region/municipalities/{municipality_id}/{action}"


def saved_active(session, municipality_id) -> bool:
    session.expire_all()
    return session.get(Municipality, municipality_id).credentials.active


def counts(session) -> tuple[int, int, int]:
    session.expire_all()
    return Campaign.query.count(), Lot.query.count(), Enrollment.query.count()


def anzio_of_lazio(session) -> int:
    """Add "Regione Lazio" with the municipality "Anzio" and return the id of Anzio."""
    lazio = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(
            username="regione.lazio@example.com", password_hash="hash", role=Role.REGION
        ),
    )
    anzio = Municipality(
        name="Anzio",
        province="NA",
        email="comune.anzio@pec.it",
        region=lazio,
        credentials=Credentials(
            username="comune.anzio@pec.it", password_hash="hash", role=Role.MUNICIPALITY
        ),
    )
    session.add_all([lazio, anzio])
    session.commit()
    return anzio.id


def test_rf_gr_3_disabled_municipality_cannot_log_in(client, seeded, campania, ottaviano):
    response = client.post(path(ottaviano, "disable"), headers=campania)

    assert response.status_code == 200
    assert response.get_json() == {
        "id": ottaviano,
        "active": False,
        "message": "Comune disabilitato",
    }
    assert saved_active(seeded.session, ottaviano) is False
    refused = login_response(client, OTTAVIANO_EMAIL)
    assert refused.status_code == 403
    assert refused.get_json()["error"]["message"] == "Account disabilitato"


def test_rf_gr_3_campaigns_of_a_disabled_municipality_stay_for_the_installers(
    client, seeded, campania, ottaviano
):
    before = counts(seeded.session)

    assert client.post(path(ottaviano, "disable"), headers=campania).status_code == 200

    assert counts(seeded.session) == before
    solesud = login(client, "solesud@example.com")
    campaigns = client.get("/api/installer/campaigns", headers=solesud)
    assert campaigns.status_code == 200
    listed = [c for c in campaigns.get_json() if c["name"] == OTTAVIANO_CAMPAIGN]
    assert len(listed) == 1
    assert listed[0]["lotCount"] > 0
    lots = client.get(f"/api/installer/campaigns/{listed[0]['id']}/lots", headers=solesud)
    assert lots.status_code == 200
    assert len(lots.get_json()["lots"]) == listed[0]["lotCount"]


def test_rf_gr_3_enabling_again_restores_the_login(client, seeded, campania, ottaviano):
    client.post(path(ottaviano, "disable"), headers=campania)

    response = client.post(path(ottaviano, "enable"), headers=campania)

    assert response.status_code == 200
    assert response.get_json() == {"id": ottaviano, "active": True, "message": "Comune riabilitato"}
    assert saved_active(seeded.session, ottaviano) is True
    restored = login_response(client, OTTAVIANO_EMAIL)
    assert restored.status_code == 200
    assert restored.get_json()["userId"] == ottaviano


@pytest.mark.parametrize("action", ["disable", "enable"])
def test_rf_gr_3_municipality_of_another_region_gives_403(client, seeded, campania, action):
    anzio = anzio_of_lazio(seeded.session)

    response = client.post(path(anzio, action), headers=campania)

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {
            "code": "FORBIDDEN",
            "message": "Comune non disponibile per la tua Regione",
            "fields": [],
        }
    }
    assert saved_active(seeded.session, anzio) is True


def test_rf_gr_3_list_shows_the_disabled_municipality(client, seeded, campania, ottaviano):
    client.post(path(ottaviano, "disable"), headers=campania)

    listed = client.get("/api/region/municipalities", headers=campania).get_json()

    assert {item["name"]: item["active"] for item in listed} == {
        "Battipaglia": True,
        "Cicciano": True,
        "Nola": True,
        "Ottaviano": False,
    }


@pytest.mark.parametrize("action", ["disable", "enable"])
@pytest.mark.parametrize(
    "username",
    [
        "admin@example.com",
        "giulia@example.com",
        "comune.cicciano@example.com",
        "solesud@example.com",
    ],
)
def test_rf_gr_3_only_the_region_may_disable_or_enable(client, seeded, ottaviano, username, action):
    response = client.post(path(ottaviano, action), headers=login(client, username))

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Operazione non consentita"
    assert saved_active(seeded.session, ottaviano) is True
    assert client.post(path(ottaviano, action)).status_code == 401

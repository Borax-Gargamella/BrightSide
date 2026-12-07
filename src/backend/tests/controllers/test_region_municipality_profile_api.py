"""Issue #74: the region changes the profile of a municipality (RF_GR_1, RF_GU_3), on the seed."""

import pytest
from werkzeug.security import check_password_hash

from models import Credentials, Municipality, Region, Role
from seed import SEED_PASSWORD, seed_database

CICCIANO_EMAIL = "comune.cicciano@example.com"
NEW_PROFILE = {"name": "Cicciano Nuova", "province": "na", "email": "Protocollo.Cicciano@PEC.it"}
NEW_EMAIL = "protocollo.cicciano@pec.it"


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
def cicciano(seeded) -> int:
    return Municipality.query.filter_by(email=CICCIANO_EMAIL).one().id


def path(municipality_id):
    return f"/api/region/municipalities/{municipality_id}"


def saved_municipality(session, municipality_id):
    session.expire_all()
    municipality = session.get(Municipality, municipality_id)
    return (
        municipality.name,
        municipality.province,
        municipality.email,
        municipality.credentials.username,
        municipality.credentials.password_hash,
    )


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


def test_rf_gr_1_put_municipality_returns_200_in_camel_case(client, seeded, campania, cicciano):
    body = NEW_PROFILE | {"regionId": 999, "password": "Hacked123!"}

    response = client.put(path(cicciano), json=body, headers=campania)

    assert response.status_code == 200
    assert response.get_json() == {
        "id": cicciano,
        "name": "Cicciano Nuova",
        "province": "NA",
        "email": NEW_EMAIL,
        "message": "Comune aggiornato con successo",
    }
    name, province, email, username, password_hash = saved_municipality(seeded.session, cicciano)
    assert (name, province, email, username) == ("Cicciano Nuova", "NA", NEW_EMAIL, NEW_EMAIL)
    assert check_password_hash(password_hash, SEED_PASSWORD)
    municipality = seeded.session.get(Municipality, cicciano)
    assert municipality.region.name == "Regione Campania"


def test_rf_gr_1_municipality_of_another_region_gives_403(client, seeded, campania):
    anzio = anzio_of_lazio(seeded.session)
    before = saved_municipality(seeded.session, anzio)

    response = client.put(path(anzio), json=NEW_PROFILE, headers=campania)

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {
            "code": "FORBIDDEN",
            "message": "Comune non disponibile per la tua Regione",
            "fields": [],
        }
    }
    assert saved_municipality(seeded.session, anzio) == before


@pytest.mark.parametrize("name", ["Ottaviano", "OTTAVIANO"])
def test_rf_gr_1_name_and_province_of_another_municipality_give_409(
    client, seeded, campania, cicciano, name
):
    before = saved_municipality(seeded.session, cicciano)

    response = client.put(
        path(cicciano),
        json={"name": name, "province": "NA", "email": CICCIANO_EMAIL},
        headers=campania,
    )

    assert response.status_code == 409
    assert response.get_json() == {
        "error": {
            "code": "CONFLICT",
            "message": "Comune già registrato nel sistema",
            "fields": ["name", "province"],
        }
    }
    assert saved_municipality(seeded.session, cicciano) == before


@pytest.mark.parametrize("email", ["comune.ottaviano@example.com", "giulia@example.com"])
def test_rf_gr_1_pec_already_used_gives_409(client, seeded, campania, cicciano, email):
    before = saved_municipality(seeded.session, cicciano)

    response = client.put(path(cicciano), json=NEW_PROFILE | {"email": email}, headers=campania)

    assert response.status_code == 409
    assert response.get_json() == {
        "error": {
            "code": "CONFLICT",
            "message": "PEC già registrata nel sistema",
            "fields": ["email"],
        }
    }
    assert saved_municipality(seeded.session, cicciano) == before


def test_rf_gu_3_new_pec_logs_in_and_old_pec_does_not(client, campania, cicciano):
    client.put(path(cicciano), json=NEW_PROFILE, headers=campania)

    new = login_response(client, NEW_EMAIL)
    old = login_response(client, CICCIANO_EMAIL)

    assert new.status_code == 200
    assert new.get_json()["role"] == "MUNICIPALITY"
    assert new.get_json()["userId"] == cicciano
    assert old.status_code == 401


def test_rf_gr_1_own_values_are_not_a_conflict(client, seeded, campania, cicciano):
    response = client.put(
        path(cicciano),
        json={"name": "CICCIANO", "province": "NA", "email": "Comune.Cicciano@Example.com"},
        headers=campania,
    )

    assert response.status_code == 200
    assert response.get_json()["email"] == CICCIANO_EMAIL
    assert saved_municipality(seeded.session, cicciano)[:4] == (
        "CICCIANO",
        "NA",
        CICCIANO_EMAIL,
        CICCIANO_EMAIL,
    )
    assert login_response(client, CICCIANO_EMAIL).status_code == 200


def test_rf_gr_1_body_that_is_not_json_lists_every_field(client, seeded, campania, cicciano):
    before = saved_municipality(seeded.session, cicciano)

    response = client.put(path(cicciano), data="name=Cicciano", headers=campania)

    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "INVALID_DATA"
    assert error["fields"] == ["name", "province", "email"]
    assert saved_municipality(seeded.session, cicciano) == before


@pytest.mark.parametrize(
    "username",
    [
        "admin@example.com",
        "giulia@example.com",
        "comune.cicciano@example.com",
        "solesud@example.com",
    ],
)
def test_rf_gr_1_only_the_region_may_change_a_municipality(client, seeded, cicciano, username):
    before = saved_municipality(seeded.session, cicciano)

    response = client.put(path(cicciano), json=NEW_PROFILE, headers=login(client, username))

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Operazione non consentita"
    assert saved_municipality(seeded.session, cicciano) == before


def test_rf_gr_1_no_token_gives_401(client, seeded, cicciano):
    response = client.put(path(cicciano), json=NEW_PROFILE)

    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "UNAUTHORIZED"

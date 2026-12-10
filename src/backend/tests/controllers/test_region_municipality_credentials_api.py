"""Issue #74: the region regenerates the credentials of a municipality (RF_GR_2, RF_GU_2)."""

import pytest
from werkzeug.security import check_password_hash

from models import Credentials, Municipality, Region, Role
from seed import SEED_PASSWORD, seed_database

CICCIANO_EMAIL = "comune.cicciano@example.com"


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
    return f"/api/region/municipalities/{municipality_id}/credentials"


def saved_credentials(session, municipality_id) -> tuple[str, str]:
    session.expire_all()
    credentials = session.get(Municipality, municipality_id).credentials
    return credentials.username, credentials.password_hash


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


def test_rf_gr_2_new_password_works_and_old_one_does_not(client, campania, cicciano):
    response = client.post(path(cicciano), headers=campania)

    assert response.status_code == 200
    password = response.get_json()["password"]
    new = login_response(client, CICCIANO_EMAIL, password)
    assert new.status_code == 200
    assert new.get_json()["role"] == "MUNICIPALITY"
    assert new.get_json()["userId"] == cicciano
    assert login_response(client, CICCIANO_EMAIL).status_code == 401


def test_rf_gr_2_post_credentials_returns_200_in_camel_case(client, campania, cicciano):
    response = client.post(path(cicciano), json={"password": "Chosen123!"}, headers=campania)

    assert response.status_code == 200
    result = response.get_json()
    assert result == {
        "municipalityId": cicciano,
        "username": CICCIANO_EMAIL,
        "password": result["password"],
        "message": "Nuove credenziali generate",
    }
    assert result["password"] != "Chosen123!"
    assert len(result["password"]) == 12


def test_rf_gr_2_new_password_is_saved_only_as_a_hash(client, seeded, campania, cicciano):
    password = client.post(path(cicciano), headers=campania).get_json()["password"]

    hashes = [credentials.password_hash for credentials in Credentials.query.all()]
    assert password not in hashes
    username, password_hash = saved_credentials(seeded.session, cicciano)
    assert username == CICCIANO_EMAIL
    assert check_password_hash(password_hash, password)


def test_rf_gr_2_municipality_of_another_region_gives_403(client, seeded, campania):
    anzio = anzio_of_lazio(seeded.session)
    before = saved_credentials(seeded.session, anzio)

    response = client.post(path(anzio), headers=campania)

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {
            "code": "FORBIDDEN",
            "message": "Comune non disponibile per la tua Regione",
            "fields": [],
        }
    }
    assert saved_credentials(seeded.session, anzio) == before


@pytest.mark.parametrize(
    "username",
    [
        "admin@example.com",
        "giulia@example.com",
        "comune.cicciano@example.com",
        "solesud@example.com",
    ],
)
def test_rf_gr_2_only_the_region_may_regenerate_credentials(client, seeded, cicciano, username):
    before = saved_credentials(seeded.session, cicciano)

    response = client.post(path(cicciano), headers=login(client, username))

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Operazione non consentita"
    assert saved_credentials(seeded.session, cicciano) == before
    assert client.post(path(cicciano)).status_code == 401

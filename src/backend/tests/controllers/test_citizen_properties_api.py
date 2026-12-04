"""Part 1 of issue #15: property endpoints on the seed data (SQLite)."""

import pytest

from models import Municipality, Property
from seed import SEED_PASSWORD, seed_database

PROPERTIES = "/api/citizen/properties"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def giulia_home(seeded):
    """Return Giulia's only property; the other seed properties belong to other citizens."""
    return (
        seeded.session.query(Property)
        .filter(Property.citizen.has(email="giulia@example.com"))
        .one()
    )


def bearer(client, username, password=SEED_PASSWORD):
    response = client.post("/api/user/login", json={"username": username, "password": password})
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def test_rf_gci_1_citizen_lists_the_properties_in_camel_case(client, seeded):
    home = giulia_home(seeded)
    cicciano = seeded.session.query(Municipality).filter_by(name="Cicciano").one()

    response = client.get(PROPERTIES, headers=bearer(client, "giulia@example.com"))

    assert response.status_code == 200
    assert response.get_json() == [
        {
            "id": home.id,
            "address": "Via Roma 10, 80033 Cicciano (NA)",
            "municipalityId": cicciano.id,
            "roofType": "A falda",
            "roofOrientation": "Sud",
            "availableArea": 30.0,
            "contractedPower": 3.0,
            "annualConsumption": 3200.0,
            "latitude": 40.9622,
            "longitude": 14.5378,
        }
    ]


def test_rf_gci_1_another_citizen_does_not_see_them(client, seeded):
    registration = {
        "firstName": "Mario",
        "lastName": "Rossi",
        "email": "mario.rossi@example.com",
        "password": "Sole2026",
    }
    client.post("/api/citizen/registration", json=registration)

    response = client.get(PROPERTIES, headers=bearer(client, "mario.rossi@example.com", "Sole2026"))

    assert response.status_code == 200
    assert response.get_json() == []


def test_rf_gci_1_list_needs_a_citizen_token(client, seeded):
    municipality = bearer(client, "comune.cicciano@example.com")

    assert client.get(PROPERTIES).status_code == 401
    assert client.get(PROPERTIES, headers=municipality).status_code == 403


def giulia_id(seeded):
    return giulia_home(seeded).citizen_id


def test_rf_gci_1_citizen_removes_a_property(client, seeded):
    extra = Property(address="Via Napoli 2", citizen_id=giulia_id(seeded))
    seeded.session.add(extra)
    seeded.session.commit()
    extra_id = extra.id
    giulia = bearer(client, "giulia@example.com")

    response = client.delete(f"{PROPERTIES}/{extra_id}", headers=giulia)

    assert response.status_code == 204
    assert response.get_data() == b""
    listed = client.get(PROPERTIES, headers=giulia).get_json()
    assert extra_id not in [item["id"] for item in listed]
    assert len(listed) == 1
    seeded.session.expire_all()
    assert seeded.session.get(Property, extra_id) is None


def test_rf_gci_1_another_citizen_cannot_remove_it_and_unknown_id_404(client, seeded):
    home_id = giulia_home(seeded).id
    registration = {
        "firstName": "Mario",
        "lastName": "Rossi",
        "email": "mario.rossi@example.com",
        "password": "Sole2026",
    }
    client.post("/api/citizen/registration", json=registration)
    mario = bearer(client, "mario.rossi@example.com", "Sole2026")

    assert client.delete(f"{PROPERTIES}/{home_id}", headers=mario).status_code == 403
    assert client.delete(f"{PROPERTIES}/99999", headers=mario).status_code == 404
    seeded.session.expire_all()
    assert seeded.session.get(Property, home_id) is not None


def test_rf_gci_1_remove_needs_a_citizen_token(client, seeded):
    home_id = giulia_home(seeded).id
    municipality = bearer(client, "comune.cicciano@example.com")

    assert client.delete(f"{PROPERTIES}/{home_id}").status_code == 401
    assert client.delete(f"{PROPERTIES}/{home_id}", headers=municipality).status_code == 403

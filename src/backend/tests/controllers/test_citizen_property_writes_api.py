"""Part 1 of issue #15: insert and edit endpoints and the municipalities, on the seed data.

The map service is replaced by a fake `geocode`: the tests never call Nominatim.
"""

import pytest

from errors import ExternalServiceError, InvalidDataError
from external.map_service_client import MapServiceClient
from models import Municipality, Property
from seed import SEED_PASSWORD, seed_database

PROPERTIES = "/api/citizen/properties"
MUNICIPALITIES = "/api/citizen/municipalities"
COORDINATES = (40.9271, 14.5274)


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def geocoded(monkeypatch):
    """Record the calls to the map service and answer with `COORDINATES`."""
    calls = []

    def geocode(self, address, municipality):
        calls.append((address, municipality))
        return COORDINATES

    monkeypatch.setattr(MapServiceClient, "geocode", geocode)
    return calls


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


def municipality_id(seeded, name):
    return seeded.session.query(Municipality).filter_by(name=name).one().id


def mario(client):
    registration = {
        "firstName": "Mario",
        "lastName": "Rossi",
        "email": "mario.rossi@example.com",
        "password": "Sole2026",
    }
    client.post("/api/citizen/registration", json=registration)
    return bearer(client, "mario.rossi@example.com", "Sole2026")


def test_rf_gci_1_citizen_adds_a_property(client, seeded, geocoded):
    ottaviano = municipality_id(seeded, "Ottaviano")
    giulia = bearer(client, "giulia@example.com")
    body = {
        "address": "Via San Giovanni 5",
        "municipalityId": ottaviano,
        "roofType": "piano",
        "roofOrientation": "sud-est",
        "availableArea": 25.5,
        "contractedPower": 4.5,
    }

    response = client.post(PROPERTIES, json=body, headers=giulia)

    assert response.status_code == 201
    saved = response.get_json()
    assert saved == body | {
        "id": saved["id"],
        "annualConsumption": None,
        "latitude": COORDINATES[0],
        "longitude": COORDINATES[1],
    }
    assert geocoded == [("Via San Giovanni 5", "Ottaviano")]
    listed = client.get(PROPERTIES, headers=giulia).get_json()
    assert [item["id"] for item in listed][-1] == saved["id"]


def test_rf_gci_1_add_with_invalid_data_lists_the_fields_in_camel_case(client, seeded, geocoded):
    body = {"address": "Via Roma 1", "municipalityId": 99999, "roofType": "a cupola"}

    response = client.post(PROPERTIES, json=body, headers=bearer(client, "giulia@example.com"))

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["roofType"]
    body["roofType"] = "piano"
    response = client.post(PROPERTIES, json=body, headers=bearer(client, "giulia@example.com"))
    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["municipalityId"]
    assert geocoded == []
    assert seeded.session.query(Property).count() == 10


def test_rf_gci_1_address_not_found_saves_nothing(client, seeded, monkeypatch):
    def not_found(self, address, municipality):
        raise InvalidDataError("Indirizzo non trovato", fields=["address"])

    monkeypatch.setattr(MapServiceClient, "geocode", not_found)
    body = {"address": "Via Inesistente 1", "municipalityId": municipality_id(seeded, "Cicciano")}

    response = client.post(PROPERTIES, json=body, headers=bearer(client, "giulia@example.com"))

    assert response.status_code == 400
    assert response.get_json()["error"]["message"] == "Indirizzo non trovato"
    assert response.get_json()["error"]["fields"] == ["address"]
    assert seeded.session.query(Property).count() == 10


def test_rf_gci_1_map_service_down_gives_503_and_saves_nothing(client, seeded, monkeypatch):
    def down(self, address, municipality):
        raise ExternalServiceError("maps")

    monkeypatch.setattr(MapServiceClient, "geocode", down)
    body = {"address": "Via Roma 1", "municipalityId": municipality_id(seeded, "Cicciano")}

    response = client.post(PROPERTIES, json=body, headers=bearer(client, "giulia@example.com"))

    assert response.status_code == 503
    assert seeded.session.query(Property).count() == 10


def test_rf_gci_1_citizen_changes_a_property(client, seeded, geocoded):
    home_id = giulia_home(seeded).id
    cicciano = municipality_id(seeded, "Cicciano")
    body = {
        "address": "Via Roma 10, 80033 Cicciano (NA)",
        "municipalityId": cicciano,
        "roofType": "a shed",
        "roofOrientation": "sud",
        "availableArea": 40,
        "contractedPower": 6,
    }

    response = client.put(
        f"{PROPERTIES}/{home_id}", json=body, headers=bearer(client, "giulia@example.com")
    )

    assert response.status_code == 200
    saved = response.get_json()
    assert saved["roofType"] == "a shed"
    assert saved["availableArea"] == 40.0
    assert saved["annualConsumption"] == 3200.0
    assert (saved["latitude"], saved["longitude"]) == (40.9622, 14.5378)
    assert geocoded == []
    seeded.session.expire_all()
    assert seeded.session.get(Property, home_id).roof_type == "a shed"


def test_rf_gci_1_a_new_address_is_geocoded_again(client, seeded, geocoded):
    home_id = giulia_home(seeded).id
    body = {"address": "Via Napoli 2", "municipalityId": municipality_id(seeded, "Cicciano")}

    response = client.put(
        f"{PROPERTIES}/{home_id}", json=body, headers=bearer(client, "giulia@example.com")
    )

    assert response.status_code == 200
    assert geocoded == [("Via Napoli 2", "Cicciano")]
    assert response.get_json()["latitude"] == COORDINATES[0]


def test_rf_gci_1_another_citizen_cannot_change_it_and_unknown_id_404(client, seeded, geocoded):
    home_id = giulia_home(seeded).id
    body = {"address": "Via Napoli 2", "municipalityId": municipality_id(seeded, "Cicciano")}
    headers = mario(client)

    assert client.put(f"{PROPERTIES}/{home_id}", json=body, headers=headers).status_code == 403
    assert client.put(f"{PROPERTIES}/99999", json=body, headers=headers).status_code == 404
    assert geocoded == []
    seeded.session.expire_all()
    assert seeded.session.get(Property, home_id).address == "Via Roma 10, 80033 Cicciano (NA)"


def test_rf_gci_1_citizen_lists_the_municipalities(client, seeded):
    response = client.get(MUNICIPALITIES, headers=bearer(client, "giulia@example.com"))

    assert response.status_code == 200
    municipalities = response.get_json()
    assert {"id": municipality_id(seeded, "Cicciano"), "name": "Cicciano", "province": "NA"} in (
        municipalities
    )
    assert all(set(item) == {"id", "name", "province"} for item in municipalities)
    names = [item["name"] for item in municipalities]
    assert names == sorted(names, key=str.lower)


def test_rf_gci_1_writes_and_municipalities_need_a_citizen_token(client, seeded):
    home_id = giulia_home(seeded).id
    municipality = bearer(client, "comune.cicciano@example.com")

    for method, path in (
        ("post", PROPERTIES),
        ("put", f"{PROPERTIES}/{home_id}"),
        ("get", MUNICIPALITIES),
    ):
        call = getattr(client, method)
        assert call(path, json={}).status_code == 401
        assert call(path, json={}, headers=municipality).status_code == 403

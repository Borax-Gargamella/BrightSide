"""Part 1 of issue #16: PUT /api/citizen/properties/<id>/consumption (SQLite)."""

import pytest

from models import Property
from seed import SEED_PASSWORD, seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def home(seeded):
    """Return Giulia's only property; the other seed properties belong to other citizens."""
    return (
        seeded.session.query(Property)
        .filter(Property.citizen.has(email="giulia@example.com"))
        .one()
    )


def bearer(client, username, password=SEED_PASSWORD):
    response = client.post("/api/user/login", json={"username": username, "password": password})
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def put(client, property_id, body, headers):
    return client.put(
        f"/api/citizen/properties/{property_id}/consumption", json=body, headers=headers
    )


def test_rf_gci_2_citizen_saves_the_consumption(client, seeded, home):
    response = put(
        client, home.id, {"annualConsumption": 4100}, bearer(client, "giulia@example.com")
    )

    assert response.status_code == 200
    assert response.get_json()["annualConsumption"] == 4100.0
    assert response.get_json()["id"] == home.id
    seeded.session.expire_all()
    assert seeded.session.get(Property, home.id).annual_consumption == 4100.0


@pytest.mark.parametrize(
    "body",
    [{"annualConsumption": 0}, {"annualConsumption": "x"}, {"annualConsumption": 10**400}, {}],
)
def test_rf_gci_2_invalid_value_gives_400_in_camel_case(client, seeded, home, body):
    response = put(client, home.id, body, bearer(client, "giulia@example.com"))

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["annualConsumption"]
    seeded.session.expire_all()
    assert seeded.session.get(Property, home.id).annual_consumption == 3200.0


def test_rf_gci_2_another_citizen_gets_403(client, seeded, home):
    client.post(
        "/api/citizen/registration",
        json={
            "firstName": "Mario",
            "lastName": "Rossi",
            "email": "mario.rossi@example.com",
            "password": "Sole2026",
        },
    )
    mario = bearer(client, "mario.rossi@example.com", "Sole2026")

    response = put(client, home.id, {"annualConsumption": 1}, mario)

    assert response.status_code == 403
    seeded.session.expire_all()
    assert seeded.session.get(Property, home.id).annual_consumption == 3200.0


def test_rf_gci_2_unknown_property_gives_404(client, seeded):
    response = put(client, 999_999, {"annualConsumption": 1}, bearer(client, "giulia@example.com"))

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


def test_rf_gci_2_needs_a_citizen_token(client, seeded, home):
    municipality = bearer(client, "comune.cicciano@example.com")

    assert put(client, home.id, {"annualConsumption": 1}, {}).status_code == 401
    assert put(client, home.id, {"annualConsumption": 1}, municipality).status_code == 403

"""Part 1 of issue #51: GET /api/citizen/properties/<id>/plant with PVGIS mocked (SQLite)."""

import pytest

from errors import ExternalServiceError
from models import Property
from seed import SEED_PASSWORD, seed_database


class FakePvgis:
    """Answers 1300 kWh per kWp per year, or raises `error` when it is set."""

    error = None

    def annual_yield_per_kwp(self, latitude, longitude, tilt, azimuth):
        if FakePvgis.error is not None:
            raise FakePvgis.error
        return 1300.0


@pytest.fixture(autouse=True)
def fake_pvgis(monkeypatch):
    FakePvgis.error = None
    monkeypatch.setattr("services.citizen.citizen_controller.PvgisClient", FakePvgis)


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def home(seeded):
    return (
        seeded.session.query(Property)
        .filter(Property.citizen.has(email="giulia@example.com"))
        .one()
    )


def bearer(client, username, password=SEED_PASSWORD):
    response = client.post("/api/user/login", json={"username": username, "password": password})
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def plant(client, property_id, headers):
    return client.get(f"/api/citizen/properties/{property_id}/plant", headers=headers)


def test_rf_gci_7_citizen_gets_the_system_in_camel_case(client, home):
    response = plant(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 200
    assert response.get_json() == {
        "systemSize": 2.0,
        "annualYield": 1300.0,
        "estimatedProduction": 2600.0,
        "limitedBy": "consumption",
        "note": None,
    }


def test_rf_gci_7_missing_data_are_listed_in_camel_case(client, seeded, home):
    home.annual_consumption = None
    home.roof_type = None
    seeded.session.commit()

    response = plant(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["roofType", "annualConsumption"]


def test_rf_gci_7_pvgis_down_gives_503(client, home):
    FakePvgis.error = ExternalServiceError(
        "pvgis", "Il servizio di calcolo non risponde, riprovare più tardi"
    )

    response = plant(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 503
    assert response.get_json()["error"]["message"] == (
        "Il servizio di calcolo non risponde, riprovare più tardi"
    )


def test_rf_gci_7_another_citizen_gets_403_and_unknown_id_404(client, home):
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

    assert plant(client, home.id, mario).status_code == 403
    assert plant(client, 999_999, mario).status_code == 404


def test_rf_gci_7_needs_a_citizen_token(client, home):
    municipality = bearer(client, "comune.cicciano@example.com")

    assert plant(client, home.id, {}).status_code == 401
    assert plant(client, home.id, municipality).status_code == 403

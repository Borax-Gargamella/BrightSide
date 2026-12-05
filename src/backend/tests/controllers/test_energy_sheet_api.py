"""Issue #48: the energy sheet endpoints of UC_GCI_15 with PVGIS mocked (SQLite)."""

import pytest

from errors import DataPersistenceError, ExternalServiceError
from models import EnergySheet, Property
from seed import SEED_PASSWORD, seed_database
from services.citizen.energy_sheet_generation_service import INCOMPLETE_DATA_MESSAGE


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
    monkeypatch.setattr("services.citizen.energy_sheet_generation_service.PvgisClient", FakePvgis)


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


def summary(client, property_id, headers):
    return client.get(
        f"/api/citizen/properties/{property_id}/energy-sheet/summary", headers=headers
    )


def test_rf_gci_15_summary_in_camel_case(client, home):
    response = summary(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 200
    assert response.get_json() == {
        "propertyData": {
            "id": home.id,
            "address": "Via Roma 10, 80033 Cicciano (NA)",
            "roofType": "A falda",
            "roofOrientation": "Sud",
            "availableArea": 30.0,
            "contractedPower": 3.0,
            "annualConsumption": 3200.0,
        }
    }


def test_tc_gci_15_6_summary_lists_the_missing_consumption_in_camel_case(client, seeded, home):
    home.annual_consumption = None
    seeded.session.commit()

    response = summary(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 400
    assert response.get_json() == {
        "error": {
            "code": "INVALID_DATA",
            "message": INCOMPLETE_DATA_MESSAGE,
            "fields": ["annualConsumption"],
        }
    }


def test_rf_gci_15_summary_lists_every_missing_field_in_camel_case(client, seeded, home):
    home.roof_orientation = None
    home.available_area = None
    home.contracted_power = None
    seeded.session.commit()

    response = summary(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == [
        "roofOrientation",
        "availableArea",
        "contractedPower",
    ]


def test_rf_gci_15_summary_of_another_citizen_gets_403_and_unknown_id_404(client, home):
    other = bearer(client, "aderente27@example.com")

    assert summary(client, home.id, other).status_code == 403
    assert summary(client, 999_999, other).status_code == 404


def test_rf_gci_15_needs_a_citizen_token(client, home):
    municipality = bearer(client, "comune.cicciano@example.com")

    assert summary(client, home.id, {}).status_code == 401
    assert summary(client, home.id, municipality).status_code == 403


def generate(client, property_id, headers):
    return client.post(
        f"/api/citizen/properties/{property_id}/energy-sheet", json={}, headers=headers
    )


def sheet(client, energy_sheet_id, headers):
    return client.get(f"/api/citizen/energy-sheets/{energy_sheet_id}", headers=headers)


def count_sheets(seeded) -> int:
    return seeded.session.query(EnergySheet).count()


def test_tc_gci_15_9_generate_returns_201(client, seeded, home):
    before = count_sheets(seeded)

    response = generate(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 201
    body = response.get_json()
    assert set(body) == {"energySheetId", "message"}
    assert body["message"] == "Scheda energetica salvata con successo"
    assert count_sheets(seeded) == before + 1
    saved = seeded.session.get(EnergySheet, body["energySheetId"])
    assert (saved.property_id, saved.citizen_id, saved.system_size) == (
        home.id,
        home.citizen_id,
        2.0,
    )


def test_tc_gci_15_8_save_failure_gives_500(client, seeded, home, monkeypatch):
    def refuse(self, property_data, property, citizen):
        raise DataPersistenceError()

    monkeypatch.setattr("dao.citizen_dao.CitizenDAO.save_energy_sheet", refuse)
    before = count_sheets(seeded)

    response = generate(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 500
    assert response.get_json() == {
        "error": {
            "code": "DATA_PERSISTENCE_ERROR",
            "message": "Errore di sistema, riprovare più tardi",
            "fields": [],
        }
    }
    assert count_sheets(seeded) == before


def test_rf_gci_15_pvgis_down_gives_503_and_saves_nothing(client, seeded, home):
    FakePvgis.error = ExternalServiceError(
        "pvgis", "Il servizio di calcolo non risponde, riprovare più tardi"
    )
    before = count_sheets(seeded)

    response = generate(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 503
    assert response.get_json()["error"]["message"] == (
        "Il servizio di calcolo non risponde, riprovare più tardi"
    )
    assert count_sheets(seeded) == before


def test_rf_gci_15_generate_with_missing_data_gives_400(client, seeded, home):
    home.annual_consumption = None
    seeded.session.commit()
    before = count_sheets(seeded)

    response = generate(client, home.id, bearer(client, "giulia@example.com"))

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["annualConsumption"]
    assert count_sheets(seeded) == before


def test_rf_gci_15_generate_for_another_citizen_gets_403_and_unknown_id_404(client, seeded, home):
    other = bearer(client, "aderente27@example.com")
    before = count_sheets(seeded)

    assert generate(client, home.id, other).status_code == 403
    assert generate(client, 999_999, other).status_code == 404
    assert count_sheets(seeded) == before


def test_rf_gci_15_get_energy_sheet(client, home):
    giulia = bearer(client, "giulia@example.com")
    energy_sheet_id = generate(client, home.id, giulia).get_json()["energySheetId"]

    response = sheet(client, energy_sheet_id, giulia)

    assert response.status_code == 200
    body = response.get_json()
    assert body == {
        "id": energy_sheet_id,
        "generationDate": body["generationDate"],
        "systemSize": 2.0,
        "batteryBenefit": None,
        "incentives": None,
        "recZone": None,
        "propertyId": home.id,
        "address": "Via Roma 10, 80033 Cicciano (NA)",
    }
    assert len(body["generationDate"]) == 10


def test_rf_gci_15_sheet_of_another_citizen_gets_403_and_unknown_id_404(client, seeded):
    giulia_sheet = (
        seeded.session.query(EnergySheet)
        .filter(EnergySheet.citizen.has(email="giulia@example.com"))
        .one()
    )
    other = bearer(client, "aderente27@example.com")

    assert sheet(client, giulia_sheet.id, other).status_code == 403
    assert sheet(client, 999_999, other).status_code == 404


def test_rf_gci_15_generation_and_reading_need_a_citizen_token(client, home):
    municipality = bearer(client, "comune.cicciano@example.com")

    assert generate(client, home.id, {}).status_code == 401
    assert generate(client, home.id, municipality).status_code == 403
    assert sheet(client, 1, {}).status_code == 401
    assert sheet(client, 1, municipality).status_code == 403


FRAME = {
    "address": "Via Roma 12, 80033 Cicciano (NA)",
    "roof_type": "Falda inclinata",
    "roof_orientation": "Sud",
    "available_area": 40.0,
    "contracted_power": 3.0,
    "annual_consumption": 3200.0,
}
"""Data of the right frame of `cp_UC_GCI_15.md`."""


def assert_missing_gives_400(client, seeded, home, field, missing, camel_case):
    """With only `field` missing, summary and generation answer 400 and add no sheet."""
    for key, value in {**FRAME, field: missing}.items():
        setattr(home, key, value)
    seeded.session.commit()
    property_id = home.id
    giulia = bearer(client, "giulia@example.com")
    before = count_sheets(seeded)
    expected = {
        "error": {
            "code": "INVALID_DATA",
            "message": INCOMPLETE_DATA_MESSAGE,
            "fields": [camel_case],
        }
    }

    for response in (summary(client, property_id, giulia), generate(client, property_id, giulia)):
        assert response.status_code == 400
        assert response.get_json() == expected
        assert "propertyData" not in response.get_json()

    assert count_sheets(seeded) == before


def test_tc_gci_15_1_missing_address_gives_400(client, seeded, home):
    assert_missing_gives_400(client, seeded, home, "address", "", "address")


def test_tc_gci_15_2_missing_roof_type_gives_400(client, seeded, home):
    assert_missing_gives_400(client, seeded, home, "roof_type", None, "roofType")


def test_tc_gci_15_3_missing_roof_orientation_gives_400(client, seeded, home):
    assert_missing_gives_400(client, seeded, home, "roof_orientation", None, "roofOrientation")


def test_tc_gci_15_4_missing_available_area_gives_400(client, seeded, home):
    assert_missing_gives_400(client, seeded, home, "available_area", None, "availableArea")


def test_tc_gci_15_5_missing_contracted_power_gives_400(client, seeded, home):
    assert_missing_gives_400(client, seeded, home, "contracted_power", None, "contractedPower")


def test_tc_gci_15_6_missing_annual_consumption_on_the_frame_gives_400(client, seeded, home):
    assert_missing_gives_400(client, seeded, home, "annual_consumption", None, "annualConsumption")

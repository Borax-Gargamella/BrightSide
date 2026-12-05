"""Issue #48: EnergySheetGenerationService on the seed data (UC_GCI_15, SQLite).

The frames are those of `docs/spec/test/cp_UC_GCI_15.md`: the property of each frame is
added to Giulia's properties, and `PlantCalculationService` is mocked, so PVGIS is never
called. N is the number of energy sheets before the test.
"""

import datetime
from unittest.mock import create_autospec

import pytest

from dao.citizen_dao import CitizenDAO
from errors import (
    DataPersistenceError,
    ExternalServiceError,
    ForbiddenError,
    InvalidDataError,
    NotFoundError,
    UnauthorizedError,
)
from models import Citizen, EnergySheet, Property
from seed import seed_database
from services.citizen.energy_sheet_generation_service import (
    INCOMPLETE_DATA_MESSAGE,
    SAVED_MESSAGE,
    EnergySheetGenerationService,
)
from services.citizen.plant_calculation_service import PlantCalculationService

NOVEMBER_26 = datetime.date(2026, 11, 26)
"""Simulated system date of the test plan."""

FRAME = {
    "address": "Via Roma 12, 80033 Cicciano (NA)",
    "roof_type": "Falda inclinata",
    "roof_orientation": "Sud",
    "available_area": 40.0,
    "contracted_power": 3.0,
    "annual_consumption": 3200.0,
}
"""Data of the right frame (TC_GCI_15_7 to TC_GCI_15_9)."""

PLANT = {
    "system_size": 2.5,
    "annual_yield": 1300.0,
    "estimated_production": 3250.0,
    "limited_by": "consumption",
    "note": None,
}


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def giulia(seeded):
    return seeded.session.query(Citizen).filter_by(email="giulia@example.com").one().id


@pytest.fixture
def other_citizen(seeded):
    return seeded.session.query(Citizen).filter_by(email="aderente27@example.com").one().id


@pytest.fixture
def frame_property(seeded, giulia):
    """Return a function that adds the frame's property of Giulia and returns its id."""

    def add(**changes) -> int:
        home = Property(**{**FRAME, **changes}, citizen_id=giulia)
        seeded.session.add(home)
        seeded.session.commit()
        return home.id

    return add


@pytest.fixture
def plant():
    plant = create_autospec(PlantCalculationService, instance=True)
    plant.calculate_plant.return_value = dict(PLANT)
    return plant


@pytest.fixture
def service(giulia, plant):
    return EnergySheetGenerationService(
        CitizenDAO(), giulia, plant_calculation=plant, clock=lambda: NOVEMBER_26
    )


class FailingDAO(CitizenDAO):
    """The citizen DAO whose save fails, as a database that refuses the sheet."""

    def save_energy_sheet(self, property_data, property, citizen):
        raise DataPersistenceError()


class FakePvgis:
    """Answers 1300 kWh per kWp per year, or raises `error` when it is set."""

    def __init__(self, error=None):
        self.error = error

    def annual_yield_per_kwp(self, latitude, longitude, tilt, azimuth):
        if self.error is not None:
            raise self.error
        return 1300.0


@pytest.fixture
def seed_home(seeded, giulia):
    """Id of Giulia's property of the seed data, with coordinates and the backend's roof values."""
    return seeded.session.query(Property).filter_by(citizen_id=giulia).one().id


def count_sheets(seeded) -> int:
    return seeded.session.query(EnergySheet).count()


def assert_missing(seeded, service, property_id, field):
    """The summary is refused with only `field` missing, and no sheet is generated."""
    before = count_sheets(seeded)

    with pytest.raises(InvalidDataError) as error:
        service.start_sheet_generation(property_id)

    assert error.value.fields == [field]
    assert error.value.message == INCOMPLETE_DATA_MESSAGE
    assert count_sheets(seeded) == before


def test_tc_gci_15_1_missing_address(seeded, service, frame_property):
    assert_missing(seeded, service, frame_property(address=""), "address")
    assert_missing(seeded, service, frame_property(address="   "), "address")


def test_tc_gci_15_2_missing_roof_type(seeded, service, frame_property):
    assert_missing(seeded, service, frame_property(roof_type=None), "roof_type")
    assert_missing(seeded, service, frame_property(roof_type=""), "roof_type")


def test_tc_gci_15_3_missing_roof_orientation(seeded, service, frame_property):
    assert_missing(seeded, service, frame_property(roof_orientation=None), "roof_orientation")


def test_tc_gci_15_4_missing_available_area(seeded, service, frame_property):
    assert_missing(seeded, service, frame_property(available_area=None), "available_area")


def test_tc_gci_15_5_missing_contracted_power(seeded, service, frame_property):
    assert_missing(seeded, service, frame_property(contracted_power=None), "contracted_power")


def test_tc_gci_15_6_missing_annual_consumption(seeded, service, frame_property):
    assert_missing(seeded, service, frame_property(annual_consumption=None), "annual_consumption")


def test_rf_gci_15_summary_of_a_complete_property(seeded, service, frame_property, plant):
    property_id = frame_property()
    before = count_sheets(seeded)

    assert service.start_sheet_generation(property_id) == {
        "property_data": {"id": property_id, **FRAME},
    }
    assert count_sheets(seeded) == before
    plant.calculate_plant.assert_not_called()


def test_rf_gci_15_every_missing_field_is_listed_in_order(service, frame_property):
    property_id = frame_property(annual_consumption=None, roof_type=None, address="")

    with pytest.raises(InvalidDataError) as error:
        service.start_sheet_generation(property_id)

    assert error.value.fields == ["address", "roof_type", "annual_consumption"]


def test_rf_gci_15_check_data_completeness(service):
    assert service.check_data_completeness(FRAME) == []
    assert service.check_data_completeness({}) == [
        "address",
        "roof_type",
        "roof_orientation",
        "available_area",
        "contracted_power",
        "annual_consumption",
    ]
    assert service.check_data_completeness({**FRAME, "roof_orientation": " "}) == [
        "roof_orientation"
    ]
    assert service.check_data_completeness({**FRAME, "available_area": 0.0}) == []


def test_rf_gci_15_property_of_another_citizen_is_forbidden(
    seeded, plant, frame_property, other_citizen
):
    service = EnergySheetGenerationService(CitizenDAO(), other_citizen, plant_calculation=plant)

    with pytest.raises(ForbiddenError):
        service.start_sheet_generation(frame_property())


def test_rf_gci_15_unknown_property_is_not_found(service):
    with pytest.raises(NotFoundError):
        service.start_sheet_generation(999_999)


def test_tc_gci_15_7_cancel_saves_nothing(seeded, service, frame_property, plant):
    property_id = frame_property()
    before = count_sheets(seeded)
    service.start_sheet_generation(property_id)

    assert service.cancel_generation() is None

    assert count_sheets(seeded) == before
    plant.calculate_plant.assert_not_called()


def test_tc_gci_15_8_save_failure_saves_nothing(seeded, giulia, plant, frame_property):
    property_id = frame_property()
    before = count_sheets(seeded)
    service = EnergySheetGenerationService(
        FailingDAO(), giulia, plant_calculation=plant, clock=lambda: NOVEMBER_26
    )
    summary = service.start_sheet_generation(property_id)["property_data"]

    with pytest.raises(DataPersistenceError) as error:
        service.generate_energy_sheet(summary)

    assert error.value.message == "Errore di sistema, riprovare più tardi"
    assert count_sheets(seeded) == before


def test_tc_gci_15_9_sheet_saved_for_property_and_citizen(seeded, service, giulia, frame_property):
    property_id = frame_property()
    before = count_sheets(seeded)
    summary = service.start_sheet_generation(property_id)["property_data"]

    result = service.generate_energy_sheet(summary)

    assert result["message"] == SAVED_MESSAGE == "Scheda energetica salvata con successo"
    assert count_sheets(seeded) == before + 1
    seeded.session.expire_all()
    sheet = seeded.session.get(EnergySheet, result["energy_sheet_id"])
    assert (sheet.property_id, sheet.citizen_id, sheet.generation_date, sheet.system_size) == (
        property_id,
        giulia,
        NOVEMBER_26,
        2.5,
    )
    assert sheet.property.address == "Via Roma 12, 80033 Cicciano (NA)"
    assert (sheet.battery_benefit, sheet.incentives, sheet.rec_zone) == (None, None, None)


def test_rf_gci_15_each_generation_adds_a_sheet(seeded, service, frame_property):
    property_id = frame_property()
    before = count_sheets(seeded)

    first = service.generate_energy_sheet({"id": property_id})
    second = service.generate_energy_sheet({"id": property_id})

    assert first["energy_sheet_id"] != second["energy_sheet_id"]
    assert count_sheets(seeded) == before + 2


def test_rf_gci_15_generate_checks_completeness_again(seeded, service, frame_property, plant):
    property_id = frame_property()
    summary = service.start_sheet_generation(property_id)["property_data"]
    home = seeded.session.get(Property, property_id)
    home.annual_consumption = None
    seeded.session.commit()
    before = count_sheets(seeded)

    with pytest.raises(InvalidDataError) as error:
        service.generate_energy_sheet(summary)

    assert error.value.fields == ["annual_consumption"]
    assert count_sheets(seeded) == before
    plant.calculate_plant.assert_not_called()


def test_rf_gci_15_generate_reads_the_property_again(seeded, service, frame_property, plant):
    property_id = frame_property()
    sent = {"id": property_id, "address": "Via Falsa 1", "available_area": 999.0}

    result = service.generate_energy_sheet(sent)

    seeded.session.expire_all()
    sheet = seeded.session.get(EnergySheet, result["energy_sheet_id"])
    assert sheet.property.address == "Via Roma 12, 80033 Cicciano (NA)"
    assert plant.calculate_plant.call_args.args[0].available_area == 40.0


def test_rf_gci_15_generate_for_a_property_of_another_citizen_is_forbidden(
    seeded, plant, frame_property, other_citizen
):
    service = EnergySheetGenerationService(CitizenDAO(), other_citizen, plant_calculation=plant)
    before = count_sheets(seeded)

    with pytest.raises(ForbiddenError):
        service.generate_energy_sheet({"id": frame_property()})

    assert count_sheets(seeded) == before


def test_rf_gci_15_generate_for_an_unknown_property_is_not_found(service):
    with pytest.raises(NotFoundError):
        service.generate_energy_sheet({"id": 999_999})
    with pytest.raises(NotFoundError):
        service.generate_energy_sheet({})


def test_rf_gci_15_citizen_that_no_longer_exists_is_unauthorized(seeded, plant, frame_property):
    property_id = frame_property()
    dao = CitizenDAO()
    dao.get_authenticated_citizen = lambda citizen_id: None
    home_owner = seeded.session.get(Property, property_id).citizen_id
    service = EnergySheetGenerationService(dao, home_owner, plant_calculation=plant)

    with pytest.raises(UnauthorizedError):
        service.generate_energy_sheet({"id": property_id})


def test_rf_gci_15_pvgis_down_saves_nothing(seeded, giulia, seed_home):
    pvgis = FakePvgis(
        ExternalServiceError("pvgis", "Il servizio di calcolo non risponde, riprovare più tardi")
    )
    service = EnergySheetGenerationService(
        CitizenDAO(), giulia, PlantCalculationService(pvgis), clock=lambda: NOVEMBER_26
    )
    before = count_sheets(seeded)

    with pytest.raises(ExternalServiceError):
        service.generate_energy_sheet({"id": seed_home})

    assert count_sheets(seeded) == before


def test_rf_gci_15_size_from_the_plant_calculation(seeded, giulia, seed_home):
    service = EnergySheetGenerationService(
        CitizenDAO(), giulia, PlantCalculationService(FakePvgis()), clock=lambda: NOVEMBER_26
    )

    result = service.generate_energy_sheet({"id": seed_home})

    seeded.session.expire_all()
    assert seeded.session.get(EnergySheet, result["energy_sheet_id"]).system_size == 2.0


def test_rf_gci_15_default_plant_calculation_uses_pvgis(giulia):
    service = EnergySheetGenerationService(CitizenDAO(), giulia)

    assert isinstance(service.plant_calculation, PlantCalculationService)

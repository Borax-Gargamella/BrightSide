"""Issue #48: EnergySheetGenerationService on the seed data (UC_GCI_15, SQLite).

The frames are those of `docs/spec/test/cp_UC_GCI_15.md`: the property of each frame is
added to Giulia's properties, and `PlantCalculationService` is mocked, so PVGIS is never
called. N is the number of energy sheets before the test.
"""

import datetime
from unittest.mock import create_autospec

import pytest

from dao.citizen_dao import CitizenDAO
from errors import ForbiddenError, InvalidDataError, NotFoundError
from models import Citizen, EnergySheet, Property
from seed import seed_database
from services.citizen.energy_sheet_generation_service import (
    INCOMPLETE_DATA_MESSAGE,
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
    return EnergySheetGenerationService(CitizenDAO(), plant, giulia, clock=lambda: NOVEMBER_26)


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
    service = EnergySheetGenerationService(CitizenDAO(), plant, other_citizen)

    with pytest.raises(ForbiddenError):
        service.start_sheet_generation(frame_property())


def test_rf_gci_15_unknown_property_is_not_found(service):
    with pytest.raises(NotFoundError):
        service.start_sheet_generation(999_999)

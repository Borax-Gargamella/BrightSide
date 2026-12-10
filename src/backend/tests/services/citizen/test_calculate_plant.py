"""Part 1 of issue #51: CitizenController.calculate_plant with mocks (RF_GCI_7)."""

from unittest.mock import create_autospec

import pytest

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import ForbiddenError, NotFoundError
from models import Property
from services.citizen.citizen_controller import CitizenController
from services.citizen.plant_calculation_service import PlantCalculationService
from services.user.user_controller import UserController

GIULIA = 7
RESULT = {
    "system_size": 2.0,
    "annual_yield": 1300.0,
    "estimated_production": 2600.0,
    "limited_by": "consumption",
    "note": None,
}


@pytest.fixture
def home():
    return Property(id=1, address="Via Roma 10", citizen_id=GIULIA)


@pytest.fixture
def dao(home):
    dao = create_autospec(CitizenDAOInterface, instance=True)
    dao.get_property.return_value = home
    return dao


@pytest.fixture
def plant():
    plant = create_autospec(PlantCalculationService, instance=True)
    plant.calculate_plant.return_value = RESULT
    return plant


@pytest.fixture
def controller(dao, plant):
    return CitizenController(
        dao, create_autospec(UserController, instance=True), plant_service=plant
    )


def test_rf_gci_7_result_of_the_service_for_the_own_property(controller, dao, plant, home):
    assert controller.calculate_plant(GIULIA, 1) == RESULT

    dao.get_property.assert_called_once_with(1)
    plant.calculate_plant.assert_called_once_with(home)


def test_rf_gci_7_property_of_another_citizen(controller, plant):
    with pytest.raises(ForbiddenError):
        controller.calculate_plant(99, 1)

    plant.calculate_plant.assert_not_called()


def test_rf_gci_7_unknown_property(controller, dao, plant):
    dao.get_property.return_value = None

    with pytest.raises(NotFoundError):
        controller.calculate_plant(GIULIA, 999)

    plant.calculate_plant.assert_not_called()


def test_rf_gci_7_default_service_uses_pvgis(dao):
    controller = CitizenController(dao, create_autospec(UserController, instance=True))

    assert isinstance(controller.plant_service, PlantCalculationService)

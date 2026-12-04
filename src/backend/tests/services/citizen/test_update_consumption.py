"""Part 1 of issue #16: yearly consumption of a property with a mocked DAO (RF_GCI_2)."""

import math
from unittest.mock import create_autospec

import pytest

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import ForbiddenError, InvalidDataError, NotFoundError
from models import Property
from services.citizen.citizen_controller import CitizenController
from services.user.user_controller import UserController

GIULIA = 7


@pytest.fixture
def home():
    return Property(id=1, address="Via Roma 10", available_area=30.0, citizen_id=GIULIA)


@pytest.fixture
def dao(home):
    dao = create_autospec(CitizenDAOInterface, instance=True)
    dao.get_property.return_value = home
    dao.save_property.side_effect = lambda item: item
    return dao


@pytest.fixture
def controller(dao):
    return CitizenController(dao, create_autospec(UserController, instance=True))


@pytest.mark.parametrize("value", [3200, 3200.5, 0.1, 100_000])
def test_rf_gci_2_valid_value_is_saved(controller, dao, home, value):
    result = controller.update_consumption(GIULIA, 1, value)

    dao.get_property.assert_called_once_with(1)
    dao.save_property.assert_called_once_with(home)
    assert home.annual_consumption == float(value)
    assert result["annual_consumption"] == float(value)
    assert result["id"] == 1
    assert result["available_area"] == 30.0


@pytest.mark.parametrize(
    "value",
    [
        0,  # zero
        -100,  # negative
        100_000.5,  # too high
        "3200",  # not a number
        "tanti",
        None,
        True,
        math.nan,
        math.inf,
        10**400,  # too large for a float
    ],
)
def test_rf_gci_2_invalid_value_is_refused(controller, dao, home, value):
    with pytest.raises(InvalidDataError) as error:
        controller.update_consumption(GIULIA, 1, value)

    assert error.value.fields == ["annual_consumption"]
    assert home.annual_consumption is None
    dao.save_property.assert_not_called()


def test_rf_gci_2_property_of_another_citizen(controller, dao, home):
    with pytest.raises(ForbiddenError):
        controller.update_consumption(99, 1, 3200)

    assert home.annual_consumption is None
    dao.save_property.assert_not_called()


def test_rf_gci_2_unknown_property(controller, dao):
    dao.get_property.return_value = None

    with pytest.raises(NotFoundError):
        controller.update_consumption(GIULIA, 999, 3200)

    dao.save_property.assert_not_called()

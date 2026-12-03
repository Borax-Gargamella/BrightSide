"""Part 1 of issue #15: properties of the citizen with a mocked DAO."""

from unittest.mock import create_autospec

import pytest

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import ForbiddenError, NotFoundError
from models import Property
from services.citizen.citizen_controller import CitizenController
from services.user.user_controller import UserController


@pytest.fixture
def dao():
    return create_autospec(CitizenDAOInterface, instance=True)


@pytest.fixture
def controller(dao):
    return CitizenController(dao, create_autospec(UserController, instance=True))


def test_rf_gci_1_list_properties_returns_the_data_of_each_property(controller, dao):
    full = {
        "id": 1,
        "address": "Via Roma 10",
        "municipality_id": 3,
        "roof_type": "a falda",
        "roof_orientation": "sud",
        "available_area": 30.0,
        "contracted_power": 3.0,
        "annual_consumption": 3200.0,
        "latitude": 40.9622,
        "longitude": 14.5378,
    }
    dao.list_properties.return_value = [
        Property(**full, citizen_id=7),
        Property(id=2, address="Via Napoli 2", citizen_id=7),
    ]

    result = controller.list_properties(7)

    dao.list_properties.assert_called_once_with(7)
    assert result == [full, dict.fromkeys(full) | {"id": 2, "address": "Via Napoli 2"}]


def test_rf_gci_1_list_properties_of_a_citizen_without_properties(controller, dao):
    dao.list_properties.return_value = []

    assert controller.list_properties(7) == []


def test_rf_gci_1_remove_deletes_a_property_of_the_citizen(controller, dao):
    dao.get_property.return_value = Property(id=4, address="Via Roma 10", citizen_id=7)
    dao.delete_property.return_value = True

    assert controller.remove_property(7, 4) is None

    dao.delete_property.assert_called_once_with(4)


def test_rf_gci_1_remove_a_property_of_another_citizen(controller, dao):
    dao.get_property.return_value = Property(id=4, address="Via Roma 10", citizen_id=8)

    with pytest.raises(ForbiddenError):
        controller.remove_property(7, 4)

    dao.delete_property.assert_not_called()


def test_rf_gci_1_remove_an_unknown_property(controller, dao):
    dao.get_property.return_value = None

    with pytest.raises(NotFoundError):
        controller.remove_property(7, 99)

    dao.delete_property.assert_not_called()


def test_rf_gci_1_remove_a_property_deleted_in_the_meantime(controller, dao):
    dao.get_property.return_value = Property(id=4, address="Via Roma 10", citizen_id=7)
    dao.delete_property.return_value = False

    with pytest.raises(NotFoundError):
        controller.remove_property(7, 4)

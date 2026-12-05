"""Part 1 of issue #15: insert and edit of a property, with mocked DAO, region and maps."""

from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import (
    DataPersistenceError,
    ExternalServiceError,
    ForbiddenError,
    InvalidDataError,
    NotFoundError,
)
from external.map_service_client_interface import MapServiceClientInterface
from models import Property
from services.citizen.citizen_controller import CitizenController
from services.region.region_controller import RegionController
from services.user.user_controller import UserController

CICCIANO = SimpleNamespace(id=3, name="Cicciano", province="NA")
NOLA = SimpleNamespace(id=4, name="Nola", province="NA")
COORDINATES = (40.9622, 14.5378)
NOT_FOUND = "Indirizzo non trovato"


@pytest.fixture
def dao():
    dao = create_autospec(CitizenDAOInterface, instance=True)
    dao.save_property.side_effect = _with_id
    return dao


@pytest.fixture
def region():
    region = create_autospec(RegionController, instance=True)
    region.get_municipality.side_effect = {3: CICCIANO, 4: NOLA}.get
    return region


@pytest.fixture
def maps():
    maps = create_autospec(MapServiceClientInterface, instance=True)
    maps.geocode.return_value = COORDINATES
    return maps


@pytest.fixture
def controller(dao, region, maps):
    return CitizenController(dao, create_autospec(UserController, instance=True), region, maps)


def _with_id(item: Property) -> Property:
    """Save of the mocked DAO: a new property gets id 10."""
    if item.id is None:
        item.id = 10
    return item


def form(**changes) -> dict:
    """The data of the form of the app, with `changes`."""
    return {
        "address": "Via Roma 10",
        "municipality_id": 3,
        "roof_type": "a falda",
        "roof_orientation": "sud",
        "available_area": 30,
        "contracted_power": 3,
    } | changes


def saved_home(**changes) -> Property:
    """Giulia's home as the DAO reads it, with coordinates and consumption."""
    data = {
        "id": 4,
        "address": "Via Roma 10",
        "municipality_id": 3,
        "roof_type": "a falda",
        "roof_orientation": "sud",
        "available_area": 30.0,
        "contracted_power": 3.0,
        "annual_consumption": 3200.0,
        "latitude": 40.9,
        "longitude": 14.5,
        "citizen_id": 7,
    }
    return Property(**(data | changes))


# Insert.


def test_rf_gci_1_add_saves_the_property_with_its_coordinates(controller, dao, maps):
    result = controller.add_property(7, form(address="  Via Roma 10 ", roof_type="A falda"))

    maps.geocode.assert_called_once_with("Via Roma 10", "Cicciano")
    saved = dao.save_property.call_args.args[0]
    assert saved.citizen_id == 7
    assert (saved.latitude, saved.longitude) == COORDINATES
    assert result == {
        "id": 10,
        "address": "Via Roma 10",
        "municipality_id": 3,
        "roof_type": "a falda",
        "roof_orientation": "sud",
        "available_area": 30.0,
        "contracted_power": 3.0,
        "annual_consumption": None,
        "latitude": 40.9622,
        "longitude": 14.5378,
    }


def test_rf_gci_1_add_with_only_address_and_municipality(controller, dao):
    result = controller.add_property(7, {"address": "Via Napoli 2", "municipality_id": 4})

    assert result["roof_type"] is None
    assert result["available_area"] is None
    assert result["latitude"] == 40.9622
    dao.save_property.assert_called_once()


def test_rf_gci_1_add_invalid_values_saves_nothing(controller, dao, maps):
    with pytest.raises(InvalidDataError) as error:
        controller.add_property(7, form(address=" ", roof_type="a cupola", available_area=0))

    assert error.value.fields == ["address", "roof_type", "available_area"]
    maps.geocode.assert_not_called()
    dao.save_property.assert_not_called()


def test_rf_gci_1_add_with_a_municipality_that_does_not_exist(controller, dao, maps):
    with pytest.raises(InvalidDataError) as error:
        controller.add_property(7, form(municipality_id=99))

    assert error.value.fields == ["municipality_id"]
    maps.geocode.assert_not_called()
    dao.save_property.assert_not_called()


def test_rf_gci_1_add_address_not_found(controller, dao, maps):
    maps.geocode.side_effect = InvalidDataError(NOT_FOUND, fields=["address"])

    with pytest.raises(InvalidDataError) as error:
        controller.add_property(7, form(address="Via Inesistente 1"))

    assert error.value.message == NOT_FOUND
    assert error.value.fields == ["address"]
    dao.save_property.assert_not_called()


def test_rf_gci_1_add_with_the_map_service_down(controller, dao, maps):
    maps.geocode.side_effect = ExternalServiceError("maps")

    with pytest.raises(ExternalServiceError):
        controller.add_property(7, form())

    dao.save_property.assert_not_called()


def test_rf_gci_1_add_refused_by_the_database(controller, dao):
    dao.save_property.side_effect = DataPersistenceError()

    with pytest.raises(DataPersistenceError):
        controller.add_property(7, form())


# Edit.


def test_rf_gci_1_update_with_a_new_address_geocodes_it_again(controller, dao, maps):
    home = saved_home()
    dao.get_property.return_value = home

    result = controller.update_property(7, 4, form(address="Via Napoli 2", municipality_id=4))

    dao.get_property.assert_called_once_with(4)
    maps.geocode.assert_called_once_with("Via Napoli 2", "Nola")
    dao.save_property.assert_called_once_with(home)
    assert result["address"] == "Via Napoli 2"
    assert result["municipality_id"] == 4
    assert (result["latitude"], result["longitude"]) == COORDINATES
    assert result["annual_consumption"] == 3200.0


def test_rf_gci_1_update_of_the_roof_only_keeps_the_coordinates(controller, dao, maps):
    dao.get_property.return_value = saved_home()

    result = controller.update_property(7, 4, form(roof_type="piano", available_area=40))

    maps.geocode.assert_not_called()
    assert result["roof_type"] == "piano"
    assert result["available_area"] == 40.0
    assert (result["latitude"], result["longitude"]) == (40.9, 14.5)


def test_rf_gci_1_update_clears_the_data_left_out(controller, dao):
    dao.get_property.return_value = saved_home()

    result = controller.update_property(7, 4, {"address": "Via Roma 10", "municipality_id": 3})

    assert result["roof_type"] is None
    assert result["contracted_power"] is None
    assert result["annual_consumption"] == 3200.0


def test_rf_gci_1_update_of_a_property_without_coordinates_geocodes_it(controller, dao, maps):
    dao.get_property.return_value = saved_home(latitude=None, longitude=None)

    result = controller.update_property(7, 4, form())

    maps.geocode.assert_called_once_with("Via Roma 10", "Cicciano")
    assert result["latitude"] == 40.9622


def test_rf_gci_1_update_with_a_municipality_that_does_not_exist(controller, dao, maps):
    dao.get_property.return_value = saved_home()

    with pytest.raises(InvalidDataError) as error:
        controller.update_property(7, 4, form(municipality_id=99))

    assert error.value.fields == ["municipality_id"]
    dao.save_property.assert_not_called()


def test_rf_gci_1_update_that_keeps_a_deleted_municipality(controller, dao, region, maps):
    dao.get_property.return_value = saved_home()
    region.get_municipality.side_effect = None
    region.get_municipality.return_value = None

    with pytest.raises(InvalidDataError) as error:
        controller.update_property(7, 4, form(roof_type="piano"))

    assert error.value.fields == ["municipality_id"]
    maps.geocode.assert_not_called()
    dao.save_property.assert_not_called()


def test_rf_gci_1_update_with_the_map_service_down_changes_nothing(controller, dao, maps):
    home = saved_home()
    dao.get_property.return_value = home
    maps.geocode.side_effect = ExternalServiceError("maps")

    with pytest.raises(ExternalServiceError):
        controller.update_property(7, 4, form(address="Via Napoli 2"))

    assert home.address == "Via Roma 10"
    assert (home.latitude, home.longitude) == (40.9, 14.5)
    dao.save_property.assert_not_called()


def test_rf_gci_1_update_address_not_found_changes_nothing(controller, dao, maps):
    home = saved_home()
    dao.get_property.return_value = home
    maps.geocode.side_effect = InvalidDataError(NOT_FOUND, fields=["address"])

    with pytest.raises(InvalidDataError):
        controller.update_property(7, 4, form(address="Via Inesistente 1"))

    assert home.address == "Via Roma 10"
    dao.save_property.assert_not_called()


def test_rf_gci_1_update_invalid_values(controller, dao):
    dao.get_property.return_value = saved_home()

    with pytest.raises(InvalidDataError) as error:
        controller.update_property(7, 4, form(contracted_power=-1))

    assert error.value.fields == ["contracted_power"]
    dao.save_property.assert_not_called()


def test_rf_gci_1_update_a_property_of_another_citizen(controller, dao, maps):
    dao.get_property.return_value = saved_home(citizen_id=8)

    with pytest.raises(ForbiddenError):
        controller.update_property(7, 4, form(address="Via Napoli 2"))

    maps.geocode.assert_not_called()
    dao.save_property.assert_not_called()


def test_rf_gci_1_update_an_unknown_property(controller, dao):
    dao.get_property.return_value = None

    with pytest.raises(NotFoundError):
        controller.update_property(7, 99, form())

    dao.save_property.assert_not_called()

"""Issue #37: `RegionController` creates and lists the municipalities of a region (RF_GR_5)."""

import logging
from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.region_dao_interface import RegionDAOInterface
from errors import ConflictError, DatabaseConnectionError, DataPersistenceError, InvalidDataError
from models import Credentials, Municipality, Role
from services.region.region_controller import (
    DUPLICATE_MUNICIPALITY_EMAIL_MESSAGE,
    DUPLICATE_MUNICIPALITY_MESSAGE,
    INVALID_MUNICIPALITY_FIELDS_MESSAGE,
    MUNICIPALITY_EMAIL_FORMAT_MESSAGE,
    MUNICIPALITY_EMAIL_MISSING_MESSAGE,
    MUNICIPALITY_EMAIL_TOO_LONG_MESSAGE,
    MUNICIPALITY_NAME_MISSING_MESSAGE,
    MUNICIPALITY_NAME_TOO_LONG_MESSAGE,
    MUNICIPALITY_REGISTERED_MESSAGE,
    PROVINCE_MISSING_MESSAGE,
    RegionController,
)
from services.user.user_controller import UserController

NAME = "Pomigliano d'Arco"
EMAIL = "comune.pomigliano@pec.it"
REGION_ID = 7


@pytest.fixture
def dao():
    dao = create_autospec(RegionDAOInterface, instance=True)
    dao.municipality_exists.return_value = False

    def save(municipality):
        municipality.id = 42
        return municipality

    dao.save_municipality.side_effect = save
    return dao


@pytest.fixture
def user_controller():
    user_controller = create_autospec(UserController, instance=True)
    user_controller.username_exists.return_value = False
    user_controller.new_credentials.side_effect = lambda username, role: (
        Credentials(username=username, password_hash="hash", role=role, active=True),
        "Gener4ted!pw",
    )
    return user_controller


@pytest.fixture
def controller(dao, user_controller):
    return RegionController(dao, user_controller)


def saved_municipality(dao) -> Municipality:
    (municipality,) = dao.save_municipality.call_args.args
    return municipality


def test_rf_gr_5_create_municipality_returns_the_credentials(controller, dao, user_controller):
    result = controller.create_municipality(
        f"  {NAME}  ", " na ", "  Comune.Pomigliano@PEC.it ", REGION_ID
    )

    assert result == {
        "municipality_id": 42,
        "username": EMAIL,
        "password": "Gener4ted!pw",
        "message": MUNICIPALITY_REGISTERED_MESSAGE,
    }
    user_controller.new_credentials.assert_called_once_with(EMAIL, Role.MUNICIPALITY)
    dao.municipality_exists.assert_called_once_with(NAME, "NA")
    municipality = saved_municipality(dao)
    assert (municipality.name, municipality.province, municipality.email) == (NAME, "NA", EMAIL)
    assert municipality.region_id == REGION_ID
    assert municipality.credentials.username == EMAIL
    assert municipality.credentials.role is Role.MUNICIPALITY


@pytest.mark.parametrize("province", ["na", "Na", " sa "])
def test_rf_gr_5_lower_case_province_is_accepted(controller, dao, province):
    controller.create_municipality(NAME, province, EMAIL, REGION_ID)

    assert saved_municipality(dao).province == province.strip().upper()


@pytest.mark.parametrize("province", ["RM", "Napoli", "", "   ", None, 3])
def test_rf_gr_5_wrong_province_code_is_invalid(controller, dao, user_controller, province):
    with pytest.raises(InvalidDataError) as error:
        controller.create_municipality(NAME, province, EMAIL, REGION_ID)

    assert error.value.fields == ["province"]
    assert error.value.message == PROVINCE_MISSING_MESSAGE
    user_controller.new_credentials.assert_not_called()
    dao.save_municipality.assert_not_called()


@pytest.mark.parametrize(
    ("name", "email", "field", "message"),
    [
        ("", EMAIL, "name", MUNICIPALITY_NAME_MISSING_MESSAGE),
        ("   ", EMAIL, "name", MUNICIPALITY_NAME_MISSING_MESSAGE),
        (None, EMAIL, "name", MUNICIPALITY_NAME_MISSING_MESSAGE),
        (12, EMAIL, "name", MUNICIPALITY_NAME_MISSING_MESSAGE),
        ("C" * 256, EMAIL, "name", MUNICIPALITY_NAME_TOO_LONG_MESSAGE),
        (NAME, "", "email", MUNICIPALITY_EMAIL_MISSING_MESSAGE),
        (NAME, None, "email", MUNICIPALITY_EMAIL_MISSING_MESSAGE),
        (NAME, "comune.pomigliano.pec.it", "email", MUNICIPALITY_EMAIL_FORMAT_MESSAGE),
        (NAME, "comune@pomigliano", "email", MUNICIPALITY_EMAIL_FORMAT_MESSAGE),
        (NAME, "a@" + "b" * 251 + ".it", "email", MUNICIPALITY_EMAIL_TOO_LONG_MESSAGE),
    ],
)
def test_rf_gr_5_one_invalid_field_gets_its_own_message(
    controller, dao, name, email, field, message
):
    with pytest.raises(InvalidDataError) as error:
        controller.create_municipality(name, "NA", email, REGION_ID)

    assert error.value.fields == [field]
    assert error.value.message == message
    dao.save_municipality.assert_not_called()


def test_rf_gr_5_longest_name_and_email_are_accepted(controller, dao):
    email = "a@" + "b" * 250 + ".it"

    controller.create_municipality("C" * 255, "NA", email, REGION_ID)

    municipality = saved_municipality(dao)
    assert (len(municipality.name), len(municipality.email)) == (255, 255)


def test_rf_gr_5_every_invalid_field_is_reported_together(controller, dao, user_controller):
    with pytest.raises(InvalidDataError) as error:
        controller.create_municipality("", "RM", "comune", REGION_ID)

    assert error.value.fields == ["name", "province", "email"]
    assert error.value.message == INVALID_MUNICIPALITY_FIELDS_MESSAGE
    dao.municipality_exists.assert_not_called()
    user_controller.new_credentials.assert_not_called()


def test_rf_gr_5_duplicate_name_and_province_is_a_conflict(controller, dao, user_controller):
    dao.municipality_exists.return_value = True

    with pytest.raises(ConflictError) as error:
        controller.create_municipality("cicciano", "NA", EMAIL, REGION_ID)

    assert error.value.fields == ["name", "province"]
    assert error.value.message == DUPLICATE_MUNICIPALITY_MESSAGE
    user_controller.new_credentials.assert_not_called()
    dao.save_municipality.assert_not_called()


def test_rf_gr_5_email_already_used_is_a_conflict(controller, dao, user_controller):
    user_controller.username_exists.return_value = True

    with pytest.raises(ConflictError) as error:
        controller.create_municipality(NAME, "NA", "Giulia@Example.com", REGION_ID)

    user_controller.username_exists.assert_called_once_with("giulia@example.com")
    assert error.value.fields == ["email"]
    assert error.value.message == DUPLICATE_MUNICIPALITY_EMAIL_MESSAGE
    user_controller.new_credentials.assert_not_called()
    dao.save_municipality.assert_not_called()


def test_rf_gr_5_duplicate_saved_by_another_request_meanwhile_is_a_conflict(controller, dao):
    # The checks pass, then another request saves the same municipality before this one.
    dao.municipality_exists.side_effect = [False, True]
    dao.save_municipality.side_effect = DataPersistenceError()

    with pytest.raises(ConflictError) as error:
        controller.create_municipality(NAME, "NA", EMAIL, REGION_ID)

    assert error.value.fields == ["name", "province"]
    assert isinstance(error.value.__cause__, DataPersistenceError)


def test_rf_gr_5_email_saved_by_another_request_meanwhile_is_a_conflict(
    controller, dao, user_controller
):
    user_controller.username_exists.side_effect = [False, True]
    dao.save_municipality.side_effect = DataPersistenceError()

    with pytest.raises(ConflictError) as error:
        controller.create_municipality(NAME, "NA", EMAIL, REGION_ID)

    assert error.value.fields == ["email"]


def test_rf_gr_5_other_persistence_error_is_raised(controller, dao):
    dao.save_municipality.side_effect = DataPersistenceError()

    with pytest.raises(DataPersistenceError):
        controller.create_municipality(NAME, "NA", EMAIL, REGION_ID)


def test_rf_gr_5_unreachable_database_is_reported(controller, dao):
    dao.save_municipality.side_effect = DatabaseConnectionError()

    with pytest.raises(DatabaseConnectionError):
        controller.create_municipality(NAME, "NA", EMAIL, REGION_ID)


def test_rf_gr_5_password_is_never_logged(controller, caplog):
    with caplog.at_level(logging.DEBUG):
        result = controller.create_municipality(NAME, "NA", EMAIL, REGION_ID)

    assert result["password"] not in caplog.text


def test_rf_gr_5_list_gives_no_credentials(controller, dao):
    dao.list_municipalities.return_value = [
        SimpleNamespace(
            id=1,
            name="Cicciano",
            province="NA",
            email="comune.cicciano@example.com",
            region_id=REGION_ID,
            credentials=SimpleNamespace(password_hash="secret", active=True),
        )
    ]

    municipalities = controller.list_region_municipalities(REGION_ID)

    dao.list_municipalities.assert_called_once_with(REGION_ID)
    assert municipalities == [
        {
            "id": 1,
            "name": "Cicciano",
            "province": "NA",
            "email": "comune.cicciano@example.com",
            "active": True,
        }
    ]


def test_rf_gr_5_installer_registration_uses_the_same_user_controller(controller, user_controller):
    assert controller.user_controller is user_controller
    assert controller.registration_service.user_controller is user_controller


def test_rf_gr_5_without_user_controller_one_is_created(dao):
    controller = RegionController(dao)

    assert isinstance(controller.user_controller, UserController)
    assert controller.registration_service.user_controller is controller.user_controller

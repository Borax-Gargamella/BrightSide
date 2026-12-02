"""Part 1 of issue #13: citizen registration and ISEE band with mocked DAOs."""

from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import ConflictError, DataPersistenceError, InvalidDataError, UnauthorizedError
from models.citizen import IseeBand
from models.credentials import Role
from services.citizen.citizen_controller import (
    DUPLICATE_EMAIL_MESSAGE,
    PASSWORD_MESSAGE,
    CitizenController,
)
from services.user.user_controller import UserController

CREDENTIALS = SimpleNamespace(username="mario.rossi@example.com")

VALID = {
    "first_name": "Mario",
    "last_name": "Rossi",
    "email": "mario.rossi@example.com",
    "password": "Sole2026",
    "isee_band": "LOW",
}


@pytest.fixture
def dao():
    dao = create_autospec(CitizenDAOInterface, instance=True)
    dao.email_exists.return_value = False
    dao.create_citizen.return_value = SimpleNamespace(id=42)
    dao.update_isee_band.return_value = True
    return dao


@pytest.fixture
def users():
    users = create_autospec(UserController, instance=True)
    users.username_exists.return_value = False
    users.new_credentials.return_value = (CREDENTIALS, VALID["password"])
    return users


@pytest.fixture
def controller(dao, users):
    return CitizenController(dao, users)


def register(controller, **changes):
    return controller.register(**(VALID | changes))


def test_rf_gci_12_valid_registration_saves_credentials_with_the_citizen(controller, dao, users):
    result = register(controller, first_name="  Mario ", email=" Mario.Rossi@Example.com ")

    assert result == {"citizen_id": 42}
    users.new_credentials.assert_called_once_with(
        "mario.rossi@example.com", Role.CITIZEN, "Sole2026"
    )
    dao.create_citizen.assert_called_once_with(
        {
            "first_name": "Mario",
            "last_name": "Rossi",
            "email": "mario.rossi@example.com",
            "isee_band": IseeBand.LOW,
        },
        CREDENTIALS,
    )
    users.create_credentials.assert_not_called()


def test_rf_gci_12_isee_band_may_be_left_out(controller, dao):
    register(controller, isee_band=None)

    assert dao.create_citizen.call_args.args[0]["isee_band"] is None


@pytest.mark.parametrize("field", ["first_name", "last_name", "email", "password"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_rf_gci_12_each_missing_field_is_reported(controller, dao, users, field, value):
    with pytest.raises(InvalidDataError) as error:
        register(controller, **{field: value})

    assert error.value.fields == [field]
    users.new_credentials.assert_not_called()
    dao.create_citizen.assert_not_called()


def test_rf_gci_12_every_invalid_field_is_reported_at_once(controller):
    with pytest.raises(InvalidDataError) as error:
        controller.register(None, "", "mario", "short", "RICH")

    assert error.value.fields == ["first_name", "last_name", "email", "password", "isee_band"]


@pytest.mark.parametrize(
    "email", ["mario", "mario@", "@example.com", "mario@example", "ma rio@example.com", 3]
)
def test_rf_gci_12_bad_email_is_refused(controller, email):
    with pytest.raises(InvalidDataError) as error:
        register(controller, email=email)

    assert error.value.fields == ["email"]


def test_rf_gci_12_too_long_name_or_email_is_refused(controller):
    with pytest.raises(InvalidDataError) as error:
        register(controller, last_name="R" * 256, email="m" * 250 + "@example.com")

    assert error.value.fields == ["last_name", "email"]


@pytest.mark.parametrize(
    "password", ["Sole202", "SoleSoleSole", "20262026", 12345678, "Sole2026" * 16 + "x"]
)
def test_rf_gci_12_weak_password_is_refused(controller, password):
    with pytest.raises(InvalidDataError) as error:
        register(controller, password=password)

    assert error.value.fields == ["password"]
    assert error.value.message == PASSWORD_MESSAGE


@pytest.mark.parametrize("band", ["RICH", "low", "", 1])
def test_rf_gci_12_unknown_isee_band_is_refused(controller, band):
    with pytest.raises(InvalidDataError) as error:
        register(controller, isee_band=band)

    assert error.value.fields == ["isee_band"]


def test_rf_gci_12_email_of_another_citizen_gives_conflict(controller, dao, users):
    dao.email_exists.return_value = True

    with pytest.raises(ConflictError) as error:
        register(controller)

    assert (error.value.status, error.value.code) == (409, "CONFLICT")
    assert error.value.message == DUPLICATE_EMAIL_MESSAGE == "Indirizzo e-mail già registrato"
    assert error.value.fields == ["email"]
    users.new_credentials.assert_not_called()


def test_rf_gci_12_username_of_another_account_gives_conflict(controller, users):
    users.username_exists.return_value = True

    with pytest.raises(ConflictError):
        register(controller, email="MARIO.ROSSI@example.com")

    users.username_exists.assert_called_once_with("mario.rossi@example.com")
    users.new_credentials.assert_not_called()


def test_rf_gci_12_email_saved_by_a_concurrent_request_gives_conflict(controller, dao, users):
    users.username_exists.side_effect = [False, True]
    dao.create_citizen.side_effect = DataPersistenceError()

    with pytest.raises(ConflictError) as error:
        register(controller)

    assert error.value.fields == ["email"]
    assert isinstance(error.value.__cause__, DataPersistenceError)


def test_rf_gci_12_other_persistence_errors_are_raised_again(controller, dao):
    dao.create_citizen.side_effect = DataPersistenceError()

    with pytest.raises(DataPersistenceError):
        register(controller)


@pytest.mark.parametrize(
    ("band", "saved"),
    [("HIGH", IseeBand.HIGH), ("LOWER_MIDDLE", IseeBand.LOWER_MIDDLE), (None, None)],
)
def test_rf_gci_3_isee_band_update(controller, dao, band, saved):
    assert controller.update_isee_band(3, band) == {"isee_band": band}

    dao.update_isee_band.assert_called_once_with(3, saved)


@pytest.mark.parametrize("band", ["RICH", "high", 4])
def test_rf_gci_3_isee_band_outside_the_enum_is_refused(controller, dao, band):
    with pytest.raises(InvalidDataError) as error:
        controller.update_isee_band(3, band)

    assert error.value.fields == ["isee_band"]
    dao.update_isee_band.assert_not_called()


def test_rf_gci_3_isee_band_of_a_missing_citizen_gives_401(controller, dao):
    dao.update_isee_band.return_value = False

    with pytest.raises(UnauthorizedError):
        controller.update_isee_band(999, "LOW")


def test_rf_gci_12_password_of_128_characters_is_accepted(controller):
    assert register(controller, password="Sole2026" * 16) == {"citizen_id": 42}

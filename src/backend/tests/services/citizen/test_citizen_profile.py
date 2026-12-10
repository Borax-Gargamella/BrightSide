"""Issue #49: profile (RF_GCI_13) and credentials (RF_GCI_11) of the citizen, mocked DAOs."""

from unittest.mock import create_autospec

import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from dao.citizen_dao_interface import CitizenDAOInterface
from dao.user_dao_interface import UserDAOInterface
from errors import ConflictError, DataPersistenceError, InvalidDataError, UnauthorizedError
from models import Citizen, Credentials, IseeBand, Role
from services.citizen.citizen_controller import (
    CREDENTIALS_UPDATED_MESSAGE,
    CURRENT_PASSWORD_MESSAGE,
    DUPLICATE_EMAIL_MESSAGE,
    NOTHING_TO_CHANGE_MESSAGE,
    PASSWORD_MESSAGE,
    PROFILE_UPDATED_MESSAGE,
    CitizenController,
)
from services.user.user_controller import WRONG_PASSWORD_MESSAGE, UserController

PASSWORD = "Sole2026"
NEW_PASSWORD = "Luna2027"
CITIZEN_ID = 7


@pytest.fixture
def citizen():
    credentials = Credentials(
        id=3,
        username="giulia@example.com",
        password_hash=generate_password_hash(PASSWORD),
        role=Role.CITIZEN,
        active=True,
    )
    return Citizen(
        id=CITIZEN_ID,
        first_name="Giulia",
        last_name="Esposito",
        email="giulia@example.com",
        isee_band=IseeBand.LOWER_MIDDLE,
        credentials=credentials,
    )


@pytest.fixture
def dao(citizen):
    dao = create_autospec(CitizenDAOInterface, instance=True)
    dao.get_authenticated_citizen.return_value = citizen
    dao.email_exists.return_value = False
    dao.save_citizen.side_effect = lambda saved: saved
    return dao


@pytest.fixture
def user_dao():
    user_dao = create_autospec(UserDAOInterface, instance=True)
    user_dao.find_credentials.return_value = None
    return user_dao


@pytest.fixture
def controller(dao, user_dao):
    return CitizenController(dao, UserController(user_dao))


def update_credentials(controller, **changes):
    values = {"current_password": PASSWORD, "new_password": NEW_PASSWORD, "new_email": None}
    return controller.update_credentials(CITIZEN_ID, **(values | changes))


# RF_GCI_13: profile


def test_rf_gci_13_get_profile_returns_the_citizen_data(controller, dao):
    assert controller.get_profile(CITIZEN_ID) == {
        "first_name": "Giulia",
        "last_name": "Esposito",
        "email": "giulia@example.com",
        "isee_band": "LOWER_MIDDLE",
    }
    dao.get_authenticated_citizen.assert_called_once_with(CITIZEN_ID)


def test_rf_gci_13_get_profile_without_isee_band(controller, citizen):
    citizen.isee_band = None

    assert controller.get_profile(CITIZEN_ID)["isee_band"] is None


@pytest.mark.parametrize(
    "call",
    [
        lambda controller: controller.get_profile(CITIZEN_ID),
        lambda controller: controller.update_profile(CITIZEN_ID, "Giulia", "Esposito"),
        lambda controller: update_credentials(controller),
    ],
    ids=["get_profile", "update_profile", "update_credentials"],
)
def test_rf_gci_13_missing_citizen_gives_401(controller, dao, call):
    dao.get_authenticated_citizen.return_value = None

    with pytest.raises(UnauthorizedError):
        call(controller)

    dao.save_citizen.assert_not_called()


def test_rf_gci_13_profile_edit_saves_the_names(controller, dao, citizen):
    result = controller.update_profile(CITIZEN_ID, "  Giuliana ", " Esposito Russo")

    assert result == {
        "first_name": "Giuliana",
        "last_name": "Esposito Russo",
        "email": "giulia@example.com",
        "isee_band": "LOWER_MIDDLE",
        "message": PROFILE_UPDATED_MESSAGE,
    }
    assert PROFILE_UPDATED_MESSAGE == "Dati personali aggiornati con successo"
    dao.save_citizen.assert_called_once_with(citizen)
    assert (citizen.first_name, citizen.last_name) == ("Giuliana", "Esposito Russo")


def test_rf_gci_13_email_and_isee_band_are_not_changed(controller, citizen):
    old_hash = citizen.credentials.password_hash

    controller.update_profile(CITIZEN_ID, "Giuliana", "Esposito")

    assert citizen.email == "giulia@example.com"
    assert citizen.isee_band is IseeBand.LOWER_MIDDLE
    assert citizen.credentials.username == "giulia@example.com"
    assert citizen.credentials.password_hash == old_hash


@pytest.mark.parametrize(
    ("first_name", "last_name", "fields"),
    [
        (None, "Esposito", ["first_name"]),
        ("Giulia", "", ["last_name"]),
        ("   ", "  ", ["first_name", "last_name"]),
        (3, "Esposito", ["first_name"]),
        ("G" * 256, "E" * 256, ["first_name", "last_name"]),
    ],
)
def test_rf_gci_13_missing_or_too_long_names_are_refused(
    controller, dao, citizen, first_name, last_name, fields
):
    with pytest.raises(InvalidDataError) as error:
        controller.update_profile(CITIZEN_ID, first_name, last_name)

    assert error.value.fields == fields
    assert error.value.message == InvalidDataError.message
    dao.save_citizen.assert_not_called()
    assert (citizen.first_name, citizen.last_name) == ("Giulia", "Esposito")


def test_rf_gci_13_names_of_255_characters_are_accepted(controller):
    result = controller.update_profile(CITIZEN_ID, "G" * 255, "E" * 255)

    assert (result["first_name"], result["last_name"]) == ("G" * 255, "E" * 255)


# RF_GCI_11: credentials


def test_rf_gci_11_new_password_is_saved_as_a_hash(controller, dao, citizen):
    result = update_credentials(controller)

    assert result == {"email": "giulia@example.com", "message": CREDENTIALS_UPDATED_MESSAGE}
    assert CREDENTIALS_UPDATED_MESSAGE == "Credenziali aggiornate con successo"
    dao.save_citizen.assert_called_once_with(citizen)
    assert check_password_hash(citizen.credentials.password_hash, NEW_PASSWORD)
    assert citizen.credentials.username == "giulia@example.com"


def test_rf_gci_11_wrong_current_password_is_refused(controller, dao, citizen):
    old_hash = citizen.credentials.password_hash

    with pytest.raises(InvalidDataError) as error:
        update_credentials(controller, current_password="Sbagliata1", new_email="g@example.com")

    assert error.value.fields == ["current_password"]
    assert error.value.message == WRONG_PASSWORD_MESSAGE
    dao.save_citizen.assert_not_called()
    assert citizen.credentials.password_hash == old_hash
    assert citizen.email == citizen.credentials.username == "giulia@example.com"


def test_rf_gci_11_wrong_current_password_with_only_a_new_email_is_refused(
    controller, dao, citizen
):
    with pytest.raises(InvalidDataError) as error:
        update_credentials(
            controller, current_password="Sbagliata1", new_password=None, new_email="g@example.com"
        )

    assert error.value.fields == ["current_password"]
    assert error.value.message == WRONG_PASSWORD_MESSAGE
    dao.save_citizen.assert_not_called()
    assert citizen.email == citizen.credentials.username == "giulia@example.com"


@pytest.mark.parametrize("current_password", [None, "", 12345678])
def test_rf_gci_11_missing_current_password_is_refused(controller, dao, current_password):
    with pytest.raises(InvalidDataError) as error:
        update_credentials(controller, current_password=current_password)

    assert error.value.fields == ["current_password"]
    assert error.value.message == CURRENT_PASSWORD_MESSAGE == "Inserire la password attuale"
    dao.save_citizen.assert_not_called()


@pytest.mark.parametrize(
    "password", ["Sole202", "SoleSoleSole", "20262026", 12345678, "Sole2026" * 16 + "x"]
)
def test_rf_gci_11_weak_new_password_is_refused(controller, dao, citizen, password):
    old_hash = citizen.credentials.password_hash

    with pytest.raises(InvalidDataError) as error:
        update_credentials(controller, new_password=password)

    assert error.value.fields == ["new_password"]
    assert error.value.message == PASSWORD_MESSAGE
    dao.save_citizen.assert_not_called()
    assert citizen.credentials.password_hash == old_hash


def test_rf_gci_11_empty_new_password_is_weak_not_missing(controller):
    with pytest.raises(InvalidDataError) as error:
        update_credentials(controller, new_password="")

    assert error.value.fields == ["new_password"]


@pytest.mark.parametrize(
    "email", ["", "   ", "mario", "mario@example", "ma rio@example.com", 3, "m" * 250 + "@ex.com"]
)
def test_rf_gci_11_invalid_new_email_is_refused(controller, dao, email):
    with pytest.raises(InvalidDataError) as error:
        update_credentials(controller, new_email=email)

    assert error.value.fields == ["new_email"]
    assert error.value.message == InvalidDataError.message
    dao.save_citizen.assert_not_called()


def test_rf_gci_11_every_invalid_field_is_reported_at_once(controller, dao):
    with pytest.raises(InvalidDataError) as error:
        update_credentials(controller, current_password="", new_password="corta", new_email="x")

    assert error.value.fields == ["current_password", "new_password", "new_email"]
    assert error.value.message == InvalidDataError.message
    dao.save_citizen.assert_not_called()


@pytest.mark.parametrize("new_email", [None, "giulia@example.com", " Giulia@Example.COM "])
def test_rf_gci_11_nothing_to_change_is_refused(controller, dao, new_email):
    with pytest.raises(InvalidDataError) as error:
        update_credentials(controller, new_password=None, new_email=new_email)

    assert error.value.fields == ["new_password", "new_email"]
    assert error.value.message == NOTHING_TO_CHANGE_MESSAGE
    assert NOTHING_TO_CHANGE_MESSAGE == "Inserire una nuova email o una nuova password"
    dao.save_citizen.assert_not_called()


def test_rf_gci_11_new_email_is_saved_in_lower_case_as_the_username(controller, dao, citizen):
    result = update_credentials(controller, new_password=None, new_email=" Giulia.E@Example.COM ")

    assert result == {"email": "giulia.e@example.com", "message": CREDENTIALS_UPDATED_MESSAGE}
    assert citizen.email == "giulia.e@example.com"
    assert citizen.credentials.username == "giulia.e@example.com"
    dao.email_exists.assert_called_once_with("giulia.e@example.com")
    dao.save_citizen.assert_called_once_with(citizen)


def test_rf_gci_11_only_new_email_keeps_the_password(controller, citizen):
    old_hash = citizen.credentials.password_hash

    update_credentials(controller, new_password=None, new_email="giulia.e@example.com")

    assert citizen.credentials.password_hash == old_hash


def test_rf_gci_11_new_email_and_new_password_together(controller, citizen):
    update_credentials(controller, new_email="giulia.e@example.com")

    assert citizen.email == citizen.credentials.username == "giulia.e@example.com"
    assert check_password_hash(citizen.credentials.password_hash, NEW_PASSWORD)


def test_rf_gci_11_own_email_in_another_case_is_not_a_conflict(controller, dao, citizen):
    dao.email_exists.return_value = True

    result = update_credentials(controller, new_email="GIULIA@example.com")

    assert result["email"] == "giulia@example.com"
    assert citizen.credentials.username == "giulia@example.com"
    dao.email_exists.assert_not_called()
    dao.save_citizen.assert_called_once_with(citizen)


@pytest.mark.parametrize("taken_by", ["citizen", "account"])
def test_rf_gci_11_email_of_another_citizen_or_account_gives_conflict(
    controller, dao, user_dao, citizen, taken_by
):
    old_hash = citizen.credentials.password_hash
    if taken_by == "citizen":
        dao.email_exists.return_value = True
    else:
        user_dao.find_credentials.return_value = Credentials(
            username="regione.campania@example.com"
        )

    with pytest.raises(ConflictError) as error:
        update_credentials(controller, new_email="Regione.Campania@example.com")

    assert error.value.fields == ["new_email"]
    assert error.value.message == DUPLICATE_EMAIL_MESSAGE
    dao.save_citizen.assert_not_called()
    assert citizen.email == citizen.credentials.username == "giulia@example.com"
    assert citizen.credentials.password_hash == old_hash


def test_rf_gci_11_email_check_comes_before_the_current_password(controller, dao):
    dao.email_exists.return_value = True

    with pytest.raises(ConflictError):
        update_credentials(controller, current_password="Sbagliata1", new_email="a@example.com")


def test_rf_gci_11_email_saved_by_a_concurrent_request_gives_conflict(controller, dao):
    dao.email_exists.side_effect = [False, True]
    dao.save_citizen.side_effect = DataPersistenceError()

    with pytest.raises(ConflictError) as error:
        update_credentials(controller, new_email="aderente01@example.com")

    assert error.value.fields == ["new_email"]
    assert error.value.message == DUPLICATE_EMAIL_MESSAGE


@pytest.mark.parametrize("new_email", [None, "giulia.e@example.com"])
def test_rf_gci_11_other_persistence_errors_stay_500(controller, dao, new_email):
    dao.save_citizen.side_effect = DataPersistenceError()

    with pytest.raises(DataPersistenceError):
        update_credentials(controller, new_email=new_email)

"""Issue #49: `UserController.change_password` and `check_password` (RF_GCI_11)."""

import logging
from unittest.mock import create_autospec

import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from dao.user_dao_interface import UserDAOInterface
from errors import InvalidDataError
from models import Credentials
from models.credentials import Role
from services.user.user_controller import WRONG_PASSWORD_MESSAGE, UserController

OLD_PASSWORD = "Sole2026"
NEW_PASSWORD = "Luna2027"


@pytest.fixture
def dao():
    return create_autospec(UserDAOInterface, instance=True)


@pytest.fixture
def credentials():
    return Credentials(
        username="giulia@example.com",
        password_hash=generate_password_hash(OLD_PASSWORD),
        role=Role.CITIZEN,
    )


def test_rf_gci_11_check_password_tells_whether_the_password_matches(dao, credentials):
    controller = UserController(dao)

    assert controller.check_password(credentials, OLD_PASSWORD)
    assert not controller.check_password(credentials, "Sbagliata1")


def test_rf_gci_11_change_password_sets_only_the_new_hash_without_saving(dao, credentials):
    UserController(dao).change_password(credentials, OLD_PASSWORD, NEW_PASSWORD)

    assert credentials.password_hash != NEW_PASSWORD
    assert check_password_hash(credentials.password_hash, NEW_PASSWORD)
    assert not check_password_hash(credentials.password_hash, OLD_PASSWORD)
    assert credentials.username == "giulia@example.com"
    assert credentials.role == Role.CITIZEN
    dao.save_credentials.assert_not_called()
    dao.update_password_hash.assert_not_called()


def test_rf_gci_11_change_password_with_a_wrong_current_password_changes_nothing(dao, credentials):
    old_hash = credentials.password_hash

    with pytest.raises(InvalidDataError) as error:
        UserController(dao).change_password(credentials, "Sbagliata1", NEW_PASSWORD)

    assert error.value.fields == ["current_password"]
    assert error.value.message == WRONG_PASSWORD_MESSAGE == "La password attuale non è corretta"
    assert credentials.password_hash == old_hash
    dao.save_credentials.assert_not_called()
    dao.update_password_hash.assert_not_called()


def test_rf_gci_11_change_password_is_never_logged(dao, credentials, caplog):
    with caplog.at_level(logging.DEBUG):
        UserController(dao).change_password(credentials, OLD_PASSWORD, NEW_PASSWORD)
        with pytest.raises(InvalidDataError):
            UserController(dao).change_password(credentials, "Sbagliata1", NEW_PASSWORD)

    for password in (OLD_PASSWORD, NEW_PASSWORD, "Sbagliata1"):
        assert password not in caplog.text

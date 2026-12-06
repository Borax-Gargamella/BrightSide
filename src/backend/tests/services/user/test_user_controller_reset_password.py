"""Issue #38: `UserController.reset_password` and `change_username` (RF_GA_2)."""

import logging
from unittest.mock import create_autospec

import pytest
from werkzeug.security import check_password_hash

from dao.user_dao import UserDAO
from dao.user_dao_interface import UserDAOInterface
from errors import NotFoundError
from models import Credentials
from seed import SEED_PASSWORD, seed_database
from services.user.credentials_manager import GENERATED_PASSWORD_LENGTH
from services.user.user_controller import UserController


@pytest.fixture
def dao():
    dao = create_autospec(UserDAOInterface, instance=True)
    dao.update_password_hash.return_value = True
    return dao


def test_rf_ga_2_reset_password_saves_only_the_hash_of_a_generated_password(dao):
    password = UserController(dao).reset_password(7)

    assert len(password) == GENERATED_PASSWORD_LENGTH
    dao.update_password_hash.assert_called_once()
    credentials_id, password_hash = dao.update_password_hash.call_args.args
    assert credentials_id == 7
    assert password_hash != password
    assert check_password_hash(password_hash, password)


def test_rf_ga_2_reset_password_of_unknown_credentials_is_not_found(dao):
    dao.update_password_hash.return_value = False

    with pytest.raises(NotFoundError):
        UserController(dao).reset_password(999999)


def test_rf_ga_2_reset_password_replaces_the_hash(database):
    seed_database()
    region = Credentials.query.filter_by(username="regione.campania@example.com").one()
    old_hash = region.password_hash

    password = UserController(UserDAO()).reset_password(region.id)

    database.session.expire_all()
    new_hash = database.session.get(Credentials, region.id).password_hash
    assert new_hash != old_hash
    assert check_password_hash(new_hash, password)
    assert not check_password_hash(new_hash, SEED_PASSWORD)


def test_rf_ga_2_reset_password_is_never_logged(dao, caplog):
    with caplog.at_level(logging.DEBUG):
        password = UserController(dao).reset_password(7)

    assert password not in caplog.text


def test_rf_ga_2_change_username_does_not_save(dao):
    credentials = Credentials(username="old@example.com", password_hash="hash")

    UserController(dao).change_username(credentials, "new@example.com")

    assert credentials.username == "new@example.com"
    assert credentials.password_hash == "hash"
    dao.save_credentials.assert_not_called()
    dao.update_password_hash.assert_not_called()

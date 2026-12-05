"""Part 1 of issue #13: credentials created by UserController and CredentialsManager."""

import string
from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest
from werkzeug.security import check_password_hash

from dao.user_dao_interface import UserDAOInterface
from models.credentials import Role
from services.user.credentials_manager import GENERATED_PASSWORD_LENGTH, CredentialsManager
from services.user.user_controller import UserController


@pytest.fixture
def dao():
    dao = create_autospec(UserDAOInterface, instance=True)
    dao.save_credentials.side_effect = lambda username, password_hash, role: SimpleNamespace(
        id=7, username=username, password_hash=password_hash, role=role
    )
    return dao


def test_rf_gci_12_create_credentials_saves_a_salted_hash(dao):
    credentials, password = UserController(dao).create_credentials(
        "mario@example.com", Role.CITIZEN, "Sole2026"
    )

    assert password == "Sole2026"
    assert credentials.password_hash != "Sole2026"
    assert check_password_hash(credentials.password_hash, "Sole2026")
    dao.save_credentials.assert_called_once_with(
        "mario@example.com", credentials.password_hash, Role.CITIZEN
    )


def test_rf_gci_12_create_credentials_without_password_generates_one(dao):
    credentials, password = UserController(dao).create_credentials(
        "comune@example.com", Role.MUNICIPALITY
    )

    assert len(password) == GENERATED_PASSWORD_LENGTH
    assert check_password_hash(credentials.password_hash, password)


def test_rf_gci_12_new_credentials_are_hashed_but_not_saved(dao):
    credentials, password = UserController(dao).new_credentials(
        "mario@example.com", Role.CITIZEN, "Sole2026"
    )

    assert password == "Sole2026"
    assert credentials.id is None
    assert (credentials.username, credentials.role) == ("mario@example.com", Role.CITIZEN)
    assert credentials.active is True
    assert check_password_hash(credentials.password_hash, "Sole2026")
    dao.save_credentials.assert_not_called()


def test_rf_gci_12_username_exists(dao):
    controller = UserController(dao)
    dao.find_credentials.return_value = None

    assert controller.username_exists("nobody@example.com") is False
    dao.find_credentials.return_value = SimpleNamespace(id=1)
    assert controller.username_exists("giulia@example.com") is True


def test_rf_gci_12_same_password_gives_different_hashes():
    manager = CredentialsManager()

    first, second = manager.hash_password("Sole2026"), manager.hash_password("Sole2026")

    assert first != second
    assert manager.check_password(SimpleNamespace(password_hash=first), "Sole2026")
    assert not manager.check_password(SimpleNamespace(password_hash=first), "Sole2027")


@pytest.mark.parametrize("attempt", range(50))
def test_rf_gci_12_generated_password_has_every_kind_of_character(attempt):
    password = CredentialsManager().generate_password()

    assert len(password) == 12
    assert any(c in string.ascii_uppercase for c in password)
    assert any(c in string.ascii_lowercase for c in password)
    assert any(c in string.digits for c in password)
    assert any(not c.isalnum() for c in password)

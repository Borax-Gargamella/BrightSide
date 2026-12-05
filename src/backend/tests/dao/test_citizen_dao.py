"""Part 1 of issue #13: CitizenDAO and the credential writes of UserDAO (SQLite)."""

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from errors import DataPersistenceError
from models import Citizen, Credentials, IseeBand, Role
from seed import seed_database

NEW_CITIZEN = {
    "first_name": "Mario",
    "last_name": "Rossi",
    "email": "mario.rossi@example.com",
    "isee_band": IseeBand.HIGH,
}


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def test_rf_gci_12_email_exists(seeded):
    assert CitizenDAO().email_exists("giulia@example.com") is True
    assert CitizenDAO().email_exists("mario.rossi@example.com") is False


def new_credentials(username="mario.rossi@example.com"):
    return Credentials(username=username, password_hash="hash", role=Role.CITIZEN, active=True)


def test_rf_gci_12_save_credentials_and_citizen(seeded):
    citizen = CitizenDAO().create_citizen(NEW_CITIZEN, new_credentials())
    seeded.session.expire_all()

    saved = seeded.session.get(Citizen, citizen.id)
    assert (saved.first_name, saved.last_name, saved.email) == (
        "Mario",
        "Rossi",
        "mario.rossi@example.com",
    )
    assert saved.isee_band is IseeBand.HIGH
    assert saved.credentials.username == "mario.rossi@example.com"
    assert saved.credentials.role is Role.CITIZEN
    assert saved.credentials.active is True


def test_rf_gci_12_duplicate_username_gives_persistence_error(seeded):
    with pytest.raises(DataPersistenceError):
        UserDAO().save_credentials("giulia@example.com", "hash", Role.CITIZEN)


@pytest.mark.parametrize(
    ("email", "username"),
    [
        ("giulia@example.com", "mario.rossi@example.com"),
        ("mario.rossi@example.com", "giulia@example.com"),
    ],
)
def test_rf_gci_12_refused_citizen_leaves_no_credentials(seeded, email, username):
    before = seeded.session.query(Credentials).count()

    with pytest.raises(DataPersistenceError):
        CitizenDAO().create_citizen(NEW_CITIZEN | {"email": email}, new_credentials(username))

    assert seeded.session.query(Credentials).count() == before
    assert seeded.session.query(Citizen).filter_by(email="mario.rossi@example.com").count() == 0


@pytest.mark.parametrize("band", [IseeBand.UPPER_MIDDLE, None])
def test_rf_gci_3_update_isee_band(seeded, band):
    giulia = seeded.session.query(Citizen).filter_by(email="giulia@example.com").one()

    assert CitizenDAO().update_isee_band(giulia.id, band) is True
    seeded.session.expire_all()

    assert seeded.session.get(Citizen, giulia.id).isee_band is band


def test_rf_gci_3_update_isee_band_of_unknown_citizen(seeded):
    assert CitizenDAO().update_isee_band(999_999, IseeBand.LOW) is False

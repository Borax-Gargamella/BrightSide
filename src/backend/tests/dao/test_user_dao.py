"""UserDAO queries used by login, on the seed data (issue #12)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import InterfaceError, OperationalError

from dao import UserDAO
from errors import DatabaseConnectionError
from models import Citizen, Credentials, Installer, Municipality, Region, Role
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def test_rf_gu_1_find_credentials_by_username(seeded):
    found = UserDAO().find_credentials("giulia@example.com")

    assert found is not None
    assert found.role == Role.CITIZEN
    assert found.active is True


def test_rf_gu_1_find_credentials_ignores_the_case(seeded):
    found = UserDAO().find_credentials("Giulia@Example.COM")

    assert found is not None
    assert found.username == "giulia@example.com"


def test_rf_gu_1_find_credentials_of_unknown_username_is_none(seeded):
    assert UserDAO().find_credentials("nobody@example.com") is None


@pytest.mark.parametrize(
    ("username", "profile"),
    [
        ("giulia@example.com", Citizen),
        ("comune.cicciano@example.com", Municipality),
        ("solesud@example.com", Installer),
        ("regione.campania@example.com", Region),
    ],
)
def test_rf_gu_1_find_profile_id_of_each_role(seeded, username, profile):
    dao = UserDAO()
    credentials = dao.find_credentials(username)
    expected = seeded.session.query(profile).filter_by(credentials_id=credentials.id).one().id

    assert dao.find_profile_id(credentials.id, credentials.role) == expected


def test_rf_gu_1_admin_has_no_profile_id(seeded):
    dao = UserDAO()
    admin = dao.find_credentials("admin@example.com")

    assert dao.find_profile_id(admin.id, Role.ADMIN) is None


def test_rf_gu_1_profile_id_of_credentials_without_profile_is_none(seeded):
    orphan = Credentials(username="orphan@example.com", password_hash="x", role=Role.CITIZEN)
    seeded.session.add(orphan)
    seeded.session.commit()

    assert UserDAO().find_profile_id(orphan.id, Role.CITIZEN) is None


def test_rf_gu_1_citizen_summary_has_name_email_and_isee_band(seeded):
    giulia = seeded.session.query(Citizen).filter_by(email="giulia@example.com").one()

    assert UserDAO().find_citizen_summary(giulia.id) == {
        "first_name": "Giulia",
        "last_name": "Esposito",
        "email": "giulia@example.com",
        "isee_band": "LOWER_MIDDLE",
    }


def test_rf_gu_1_citizen_summary_of_unknown_id_is_none(seeded):
    assert UserDAO().find_citizen_summary(999_999) is None


@pytest.mark.parametrize(
    "error",
    [
        OperationalError("SELECT", {}, Exception("connection refused")),
        InterfaceError("SELECT", {}, Exception("connection closed")),
    ],
)
def test_rf_gr_4_find_credentials_with_the_database_unreachable(seeded, error):
    with (
        patch.object(seeded.session, "scalars", side_effect=error),
        patch.object(seeded.session, "rollback", side_effect=error),
        pytest.raises(DatabaseConnectionError) as caught,
    ):
        UserDAO().find_credentials("giulia@example.com")

    assert caught.value.status == 503

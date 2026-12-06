"""Issue #38: `AdminDAO.get_region` and `save_region` of a changed region (SQLite)."""

from unittest.mock import patch

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import OperationalError

from dao.admin_dao import AdminDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Credentials, Region, Role
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def campania_id(session) -> int:
    return session.query(Region).filter_by(name="Regione Campania").one().id


def test_rf_ga_2_get_region_with_its_credentials(seeded):
    region = AdminDAO().get_region(campania_id(seeded.session))

    assert region.name == "Regione Campania"
    assert region.email == "regione.campania@example.com"
    assert region.credentials.username == "regione.campania@example.com"
    assert region.credentials.role is Role.REGION


def test_rf_ga_2_get_region_loads_the_credentials_in_the_same_query(seeded):
    region_id = campania_id(seeded.session)
    seeded.session.expunge_all()

    region = AdminDAO().get_region(region_id)

    assert "credentials" not in inspect(region).unloaded
    seeded.session.expunge(region)
    assert region.credentials.username == "regione.campania@example.com"


def test_rf_ga_2_get_region_of_unknown_id_is_none(seeded):
    assert AdminDAO().get_region(999999) is None


def test_rf_ga_2_save_region_saves_the_changes_and_the_username(seeded):
    dao = AdminDAO()
    region = dao.get_region(campania_id(seeded.session))
    region.name = "Regione Campania (giunta)"
    region.email = "giunta.campania@example.com"
    region.credentials.username = "giunta.campania@example.com"
    regions, credentials = Region.query.count(), Credentials.query.count()

    dao.save_region(region)

    seeded.session.expire_all()
    saved = seeded.session.get(Region, region.id)
    assert (saved.name, saved.email) == (
        "Regione Campania (giunta)",
        "giunta.campania@example.com",
    )
    assert saved.credentials.username == "giunta.campania@example.com"
    assert (Region.query.count(), Credentials.query.count()) == (regions, credentials)


def test_rf_ga_2_username_already_used_changes_nothing(seeded):
    dao = AdminDAO()
    region = dao.get_region(campania_id(seeded.session))
    region.email = "admin@example.com"
    region.credentials.username = "admin@example.com"

    with pytest.raises(DataPersistenceError):
        dao.save_region(region)

    seeded.session.expire_all()
    saved = seeded.session.get(Region, region.id)
    assert saved.email == "regione.campania@example.com"
    assert saved.credentials.username == "regione.campania@example.com"


def test_rf_ga_2_unreachable_database_while_reading_is_a_database_connection_error(seeded):
    unreachable = OperationalError("SELECT", {}, Exception("connection refused"))

    with (
        patch.object(seeded.session, "get", side_effect=unreachable),
        patch.object(seeded.session, "rollback", side_effect=unreachable),
        pytest.raises(DatabaseConnectionError),
    ):
        AdminDAO().get_region(1)

"""Issue #36: `AdminDAO` on the seed data (SQLite)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.admin_dao import AdminDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Credentials, Region, Role
from seed import seed_database


def new_region(name="Regione Lazio", email="regione.lazio@example.com", username=None):
    return Region(
        name=name,
        email=email,
        credentials=Credentials(username=username or email, password_hash="hash", role=Role.REGION),
    )


def test_rf_ga_1_region_email_exists_only_for_registered_ones_ignoring_case(database):
    seed_database()

    assert AdminDAO().region_email_exists("regione.campania@example.com") is True
    assert AdminDAO().region_email_exists("Regione.Campania@Example.com") is True
    assert AdminDAO().region_email_exists("regione.lazio@example.com") is False


def test_rf_ga_1_save_region_saves_it_with_its_credentials(database):
    seed_database()

    saved = AdminDAO().save_region(new_region())

    database.session.expire_all()
    region = database.session.get(Region, saved.id)
    assert region.name == "Regione Lazio"
    assert region.email == "regione.lazio@example.com"
    assert region.credentials.username == "regione.lazio@example.com"
    assert region.credentials.role is Role.REGION


def test_rf_ga_1_username_already_used_saves_nothing(database):
    seed_database()
    regions = Region.query.count()
    credentials = Credentials.query.count()

    with pytest.raises(DataPersistenceError):
        AdminDAO().save_region(new_region(username="admin@example.com"))

    assert Region.query.count() == regions
    assert Credentials.query.count() == credentials


def test_rf_ga_1_list_regions_by_name(database):
    seed_database()
    AdminDAO().save_region(new_region("regione Basilicata", "basilicata@example.com"))
    AdminDAO().save_region(new_region())

    regions = AdminDAO().list_regions()

    assert [region.name for region in regions] == [
        "regione Basilicata",
        "Regione Campania",
        "Regione Lazio",
    ]


def test_rf_ga_1_list_regions_of_an_empty_database_is_empty(database):
    assert AdminDAO().list_regions() == []


def test_rf_ga_1_connection_lost_while_saving_is_a_database_connection_error(database):
    seed_database()
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(database.session, "commit", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        AdminDAO().save_region(new_region())


def test_rf_ga_1_connection_lost_also_for_the_rollback_is_a_database_connection_error(database):
    seed_database()
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(database.session, "commit", side_effect=lost),
        patch.object(database.session, "rollback", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        AdminDAO().save_region(new_region())


def test_rf_ga_1_unreachable_database_is_a_database_connection_error(database):
    seed_database()
    unreachable = OperationalError("SELECT", {}, Exception("connection refused"))

    with (
        patch.object(database.session, "scalar", side_effect=unreachable),
        patch.object(database.session, "scalars", side_effect=unreachable),
        patch.object(database.session, "rollback", side_effect=unreachable),
    ):
        with pytest.raises(DatabaseConnectionError):
            AdminDAO().region_email_exists("regione.lazio@example.com")
        with pytest.raises(DatabaseConnectionError):
            AdminDAO().list_regions()

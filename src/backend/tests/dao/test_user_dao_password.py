"""Issue #38: `UserDAO.update_password_hash` on the seed data (SQLite)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

from dao import UserDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Credentials
from seed import seed_database

REGION_USERNAME = "regione.campania@example.com"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def test_rf_ga_2_update_password_hash_replaces_only_that_hash(seeded):
    region = UserDAO().find_credentials(REGION_USERNAME)
    admin_hash = UserDAO().find_credentials("admin@example.com").password_hash

    assert UserDAO().update_password_hash(region.id, "new-hash") is True

    seeded.session.expire_all()
    assert seeded.session.get(Credentials, region.id).password_hash == "new-hash"
    assert UserDAO().find_credentials("admin@example.com").password_hash == admin_hash


def test_rf_ga_2_update_password_hash_of_unknown_credentials_is_false(seeded):
    before = {c.id: c.password_hash for c in Credentials.query.all()}

    assert UserDAO().update_password_hash(999999, "new-hash") is False

    seeded.session.expire_all()
    assert {c.id: c.password_hash for c in Credentials.query.all()} == before


def test_rf_ga_2_connection_lost_while_updating_is_a_database_connection_error(seeded):
    region = UserDAO().find_credentials(REGION_USERNAME)
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "commit", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        UserDAO().update_password_hash(region.id, "new-hash")


def test_rf_ga_2_connection_lost_also_for_the_rollback_is_a_database_connection_error(seeded):
    region = UserDAO().find_credentials(REGION_USERNAME)
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "commit", side_effect=lost),
        patch.object(seeded.session, "rollback", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        UserDAO().update_password_hash(region.id, "new-hash")


def test_rf_ga_2_refused_write_is_a_data_persistence_error(seeded):
    region = UserDAO().find_credentials(REGION_USERNAME)
    refused = IntegrityError("UPDATE", {}, Exception("refused"))

    with (
        patch.object(seeded.session, "commit", side_effect=refused),
        pytest.raises(DataPersistenceError),
    ):
        UserDAO().update_password_hash(region.id, "new-hash")

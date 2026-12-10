"""Issue #74: `UserDAO.update_active` on the seed data (SQLite)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

from dao import UserDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Credentials
from seed import seed_database

MUNICIPALITY_USERNAME = "comune.ottaviano@example.com"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _municipality(seeded) -> Credentials:
    return UserDAO().find_credentials(MUNICIPALITY_USERNAME)


def test_rf_gr_3_update_active_changes_only_that_flag(seeded):
    credentials = _municipality(seeded)
    before = {c.id: (c.username, c.password_hash, c.active) for c in Credentials.query.all()}

    assert UserDAO().update_active(credentials.id, False) is True

    seeded.session.expire_all()
    after = {c.id: (c.username, c.password_hash, c.active) for c in Credentials.query.all()}
    username, password_hash, _ = before[credentials.id]
    assert after.pop(credentials.id) == (username, password_hash, False)
    before.pop(credentials.id)
    assert after == before

    assert UserDAO().update_active(credentials.id, True) is True
    seeded.session.expire_all()
    assert seeded.session.get(Credentials, credentials.id).active is True


def test_rf_gr_3_update_active_of_unknown_credentials_is_false(seeded):
    before = {c.id: c.active for c in Credentials.query.all()}

    assert UserDAO().update_active(999999, False) is False

    seeded.session.expire_all()
    assert {c.id: c.active for c in Credentials.query.all()} == before


def test_rf_gr_3_connection_lost_while_updating_is_a_database_connection_error(seeded):
    credentials = _municipality(seeded)
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "commit", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        UserDAO().update_active(credentials.id, False)


def test_rf_gr_3_connection_lost_also_for_the_rollback_is_a_database_connection_error(seeded):
    credentials = _municipality(seeded)
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "commit", side_effect=lost),
        patch.object(seeded.session, "rollback", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        UserDAO().update_active(credentials.id, False)


def test_rf_gr_3_refused_write_is_a_data_persistence_error(seeded):
    credentials = _municipality(seeded)
    refused = IntegrityError("UPDATE", {}, Exception("refused"))

    with (
        patch.object(seeded.session, "commit", side_effect=refused),
        pytest.raises(DataPersistenceError),
    ):
        UserDAO().update_active(credentials.id, False)

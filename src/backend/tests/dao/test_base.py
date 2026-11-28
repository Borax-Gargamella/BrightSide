import pytest
from werkzeug.security import generate_password_hash

from dao.base import transaction
from errors import DataPersistenceError
from models import Credentials, Role


def _credentials(username):
    return Credentials(
        username=username, password_hash=generate_password_hash("Password1"), role=Role.ADMIN
    )


def test_transaction_commits_when_the_block_ends(database):
    with transaction() as session:
        session.add(_credentials("admin@example.com"))

    database.session.rollback()
    assert database.session.query(Credentials).count() == 1


def test_transaction_rolls_back_and_raises_data_persistence_error_on_database_error(database):
    database.session.add(_credentials("admin@example.com"))
    database.session.commit()

    with pytest.raises(DataPersistenceError) as raised, transaction() as session:
        session.add(_credentials("other@example.com"))
        session.add(_credentials("admin@example.com"))

    assert raised.value.status == 500
    assert raised.value.code == "DATA_PERSISTENCE_ERROR"
    assert database.session.query(Credentials).count() == 1


def test_transaction_rolls_back_and_lets_other_errors_through(database):
    with pytest.raises(ValueError), transaction() as session:
        session.add(_credentials("admin@example.com"))
        session.flush()
        raise ValueError("boom")

    assert database.session.query(Credentials).count() == 0

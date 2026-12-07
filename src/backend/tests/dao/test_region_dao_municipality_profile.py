"""Issue #74: `RegionDAO.update_municipality` saves a changed municipality (RF_GR_1)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.region_dao import RegionDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Credentials, Municipality
from seed import seed_database

CICCIANO_EMAIL = "comune.cicciano@example.com"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def cicciano(dao) -> Municipality:
    municipality_id = Municipality.query.filter_by(email=CICCIANO_EMAIL).one().id
    return dao.get_authenticated_municipality(municipality_id)


def test_rf_gr_1_update_municipality_saves_the_changes_and_the_username(seeded):
    dao = RegionDAO()
    municipality = cicciano(dao)
    municipality.name = "Cicciano Nuova"
    municipality.province = "SA"
    municipality.email = "protocollo.cicciano@pec.it"
    municipality.credentials.username = "protocollo.cicciano@pec.it"
    counts = Municipality.query.count(), Credentials.query.count()

    saved = dao.update_municipality(municipality)

    assert saved is municipality
    seeded.session.expire_all()
    row = seeded.session.get(Municipality, municipality.id)
    assert (row.name, row.province, row.email) == (
        "Cicciano Nuova",
        "SA",
        "protocollo.cicciano@pec.it",
    )
    assert row.credentials.username == "protocollo.cicciano@pec.it"
    assert (Municipality.query.count(), Credentials.query.count()) == counts


def test_rf_gr_1_username_already_used_changes_nothing(seeded):
    dao = RegionDAO()
    municipality = cicciano(dao)
    municipality.name = "Cicciano Nuova"
    municipality.email = "giulia@example.com"
    municipality.credentials.username = "giulia@example.com"

    with pytest.raises(DataPersistenceError):
        dao.update_municipality(municipality)

    seeded.session.expire_all()
    row = seeded.session.get(Municipality, municipality.id)
    assert (row.name, row.email) == ("Cicciano", CICCIANO_EMAIL)
    assert row.credentials.username == CICCIANO_EMAIL


def test_rf_gr_1_connection_lost_while_saving_is_a_database_connection_error(seeded):
    dao = RegionDAO()
    municipality = cicciano(dao)
    municipality.name = "Cicciano Nuova"
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "commit", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        dao.update_municipality(municipality)

    with (
        patch.object(seeded.session, "commit", side_effect=lost),
        patch.object(seeded.session, "rollback", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        dao.update_municipality(municipality)

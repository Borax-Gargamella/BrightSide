"""Issue #48: the CitizenDAO methods of UC_GCI_15, energy sheet generation (SQLite)."""

import pytest

from dao.citizen_dao import CitizenDAO
from models import Citizen, Property
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def giulia(seeded):
    return seeded.session.query(Citizen).filter_by(email="giulia@example.com").one()


@pytest.fixture
def home(seeded, giulia):
    return seeded.session.query(Property).filter_by(citizen_id=giulia.id).one()


def test_rf_gci_15_get_property_data_returns_the_property(seeded, home):
    home_id = home.id
    seeded.session.expire_all()

    read = CitizenDAO().get_property_data(home_id)

    assert (read.id, read.address, read.annual_consumption) == (
        home_id,
        "Via Roma 10, 80033 Cicciano (NA)",
        3200.0,
    )


def test_rf_gci_15_get_property_data_of_an_unknown_id_is_none(seeded):
    assert CitizenDAO().get_property_data(999_999) is None

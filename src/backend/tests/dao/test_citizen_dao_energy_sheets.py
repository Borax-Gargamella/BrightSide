"""Issue #48: the CitizenDAO methods of UC_GCI_15, energy sheet generation (SQLite)."""

import datetime

import pytest

from dao.citizen_dao import CitizenDAO
from errors import DataPersistenceError
from models import Citizen, EnergySheet, Property
from seed import seed_database

NOVEMBER_26 = datetime.date(2026, 11, 26)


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


def test_rf_gci_15_get_authenticated_citizen(giulia):
    dao = CitizenDAO()

    assert dao.get_authenticated_citizen(giulia.id).email == "giulia@example.com"
    assert dao.get_authenticated_citizen(999_999) is None


def test_tc_gci_15_9_save_links_property_citizen_and_date(seeded, giulia, home):
    before = seeded.session.query(EnergySheet).count()
    data = {"generation_date": NOVEMBER_26, "system_size": 2.5, "id": home.id}

    saved = CitizenDAO().save_energy_sheet(data, home, giulia)
    seeded.session.expire_all()

    assert seeded.session.query(EnergySheet).count() == before + 1
    read = seeded.session.get(EnergySheet, saved.id)
    assert (read.property_id, read.citizen_id, read.generation_date, read.system_size) == (
        home.id,
        giulia.id,
        NOVEMBER_26,
        2.5,
    )
    assert (read.battery_benefit, read.incentives, read.rec_zone) == (None, None, None)


def test_tc_gci_15_8_refused_sheet_leaves_no_row(seeded, giulia, home):
    before = seeded.session.query(EnergySheet).count()
    data = {"generation_date": NOVEMBER_26, "system_size": None}

    with pytest.raises(DataPersistenceError):
        CitizenDAO().save_energy_sheet(data, home, giulia)

    seeded.session.expire_all()
    assert seeded.session.query(EnergySheet).count() == before


def test_rf_gci_15_get_energy_sheet(seeded, giulia, home):
    saved_id = (
        CitizenDAO()
        .save_energy_sheet({"generation_date": NOVEMBER_26, "system_size": 2.5}, home, giulia)
        .id
    )
    seeded.session.expire_all()

    read = CitizenDAO().get_energy_sheet(saved_id)

    assert (read.id, read.citizen_id, read.property.address) == (
        saved_id,
        giulia.id,
        "Via Roma 10, 80033 Cicciano (NA)",
    )
    assert CitizenDAO().get_energy_sheet(999_999) is None

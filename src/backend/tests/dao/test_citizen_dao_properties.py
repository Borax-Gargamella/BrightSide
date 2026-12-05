"""Part 1 of issue #15: the property methods of CitizenDAO (SQLite)."""

import pytest
from sqlalchemy import text

from dao.citizen_dao import CitizenDAO
from errors import DataPersistenceError
from models import Citizen, Credentials, EnergySheet, IseeBand, Property, Role
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def giulia(seeded):
    return seeded.session.query(Citizen).filter_by(email="giulia@example.com").one().id


@pytest.fixture
def mario(seeded):
    data = {
        "first_name": "Mario",
        "last_name": "Rossi",
        "email": "mario.rossi@example.com",
        "isee_band": IseeBand.HIGH,
    }
    credentials = Credentials(
        username=data["email"], password_hash="hash", role=Role.CITIZEN, active=True
    )
    return CitizenDAO().create_citizen(data, credentials).id


def test_rf_gci_1_list_properties_returns_only_those_of_the_citizen(giulia, mario):
    dao = CitizenDAO()
    second = dao.save_property(Property(address="Via Napoli 2", citizen_id=giulia))
    dao.save_property(Property(address="Via Milano 3", citizen_id=mario))

    properties = dao.list_properties(giulia)

    assert [item.address for item in properties] == [
        "Via Roma 10, 80033 Cicciano (NA)",
        "Via Napoli 2",
    ]
    assert properties[1].id == second.id


def test_rf_gci_1_list_properties_is_empty_without_properties(mario):
    assert CitizenDAO().list_properties(mario) == []


def test_rf_gci_1_get_property(seeded, giulia):
    saved_id = CitizenDAO().save_property(Property(address="Via Napoli 2", citizen_id=giulia)).id
    seeded.session.expire_all()

    read = CitizenDAO().get_property(saved_id)

    assert (read.address, read.citizen_id) == ("Via Napoli 2", giulia)
    assert CitizenDAO().get_property(999_999) is None


def test_rf_gci_1_save_property_keeps_the_changes(seeded, giulia):
    dao = CitizenDAO()
    saved = dao.save_property(Property(address="Via Napoli 2", citizen_id=giulia))
    saved.address = "Via Verdi 4"
    saved.available_area = 25.5

    dao.save_property(saved)
    seeded.session.expire_all()

    read = dao.get_property(saved.id)
    assert (read.address, read.available_area) == ("Via Verdi 4", 25.5)


def test_rf_gci_1_refused_property_is_not_saved(seeded, giulia):
    before = seeded.session.query(Property).count()

    with pytest.raises(DataPersistenceError):
        CitizenDAO().save_property(Property(address=None, citizen_id=giulia))

    assert seeded.session.query(Property).count() == before


def test_rf_gci_1_delete_property(giulia):
    dao = CitizenDAO()
    saved_id = dao.save_property(Property(address="Via Napoli 2", citizen_id=giulia)).id

    assert dao.delete_property(saved_id) is True
    assert dao.get_property(saved_id) is None


def test_rf_gci_1_delete_unknown_property(seeded):
    assert CitizenDAO().delete_property(999_999) is False


def test_rf_gci_1_property_deleted_by_another_request_is_not_found(giulia, seeded):
    dao = CitizenDAO()
    saved_id = dao.save_property(Property(address="Via Napoli 2", citizen_id=giulia)).id
    home = dao.get_property(saved_id)  # read by the service, as in remove_property
    with seeded.engine.begin() as other_request:
        other_request.execute(text("DELETE FROM property WHERE id = :id"), {"id": saved_id})

    assert dao.delete_property(saved_id) is False
    assert home is not None


def test_rf_gci_1_property_with_energy_sheets_is_not_deleted(seeded):
    sheet = (
        seeded.session.query(EnergySheet)
        .filter(EnergySheet.citizen.has(email="giulia@example.com"))
        .one()
    )
    sheet_id, property_id = sheet.id, sheet.property_id

    with pytest.raises(DataPersistenceError):
        CitizenDAO().delete_property(property_id)

    seeded.session.expire_all()
    assert CitizenDAO().get_property(property_id) is not None
    assert seeded.session.get(EnergySheet, sheet_id).property_id == property_id

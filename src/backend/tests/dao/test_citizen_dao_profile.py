"""Issue #49: `CitizenDAO.save_citizen` of a changed citizen (SQLite)."""

import pytest

from dao.citizen_dao import CitizenDAO
from errors import DataPersistenceError
from models import Citizen, Credentials, IseeBand
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def giulia_id(session) -> int:
    return session.query(Citizen).filter_by(email="giulia@example.com").one().id


def test_rf_gci_13_save_citizen_saves_citizen_and_credentials_together(seeded):
    dao = CitizenDAO()
    citizen = dao.get_authenticated_citizen(giulia_id(seeded.session))
    citizen.first_name = "Giuliana"
    citizen.last_name = "Esposito Russo"
    citizen.email = "giuliana@example.com"
    citizen.credentials.username = "giuliana@example.com"
    citizen.credentials.password_hash = "new-hash"
    citizens, credentials = Citizen.query.count(), Credentials.query.count()

    assert dao.save_citizen(citizen) is citizen

    seeded.session.expire_all()
    saved = seeded.session.get(Citizen, citizen.id)
    assert (saved.first_name, saved.last_name, saved.email) == (
        "Giuliana",
        "Esposito Russo",
        "giuliana@example.com",
    )
    assert saved.isee_band is IseeBand.LOWER_MIDDLE
    assert saved.credentials.username == "giuliana@example.com"
    assert saved.credentials.password_hash == "new-hash"
    assert (Citizen.query.count(), Credentials.query.count()) == (citizens, credentials)


@pytest.mark.parametrize(
    ("email", "username"),
    [
        ("aderente01@example.com", "giuliana@example.com"),
        ("giuliana@example.com", "regione.campania@example.com"),
    ],
)
def test_rf_gci_11_save_citizen_with_a_used_email_saves_nothing(seeded, email, username):
    dao = CitizenDAO()
    citizen = dao.get_authenticated_citizen(giulia_id(seeded.session))
    old_hash = citizen.credentials.password_hash
    citizen.first_name = "Giuliana"
    citizen.email = email
    citizen.credentials.username = username
    citizen.credentials.password_hash = "new-hash"

    with pytest.raises(DataPersistenceError):
        dao.save_citizen(citizen)

    seeded.session.expire_all()
    saved = seeded.session.get(Citizen, citizen.id)
    assert (saved.first_name, saved.email) == ("Giulia", "giulia@example.com")
    assert saved.credentials.username == "giulia@example.com"
    assert saved.credentials.password_hash == old_hash

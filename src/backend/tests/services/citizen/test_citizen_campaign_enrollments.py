"""Issue #40: `CitizenController.list_campaign_enrollments` (RF_GCO_4) on the seed data (SQLite).

"Cicciano Solare" has one enrollment: Giulia Esposito's, with the energy sheet of her home in
Cicciano, the package "Impianto + batteria" and the ISEE band `LOWER_MIDDLE`.
"""

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from models import Campaign
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.user.user_controller import UserController


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _campaign_id(database, name):
    return database.session.query(Campaign).filter_by(name=name).one().id


def _list(database, name):
    controller = CitizenController(CitizenDAO(), UserController(UserDAO()))
    return controller.list_campaign_enrollments(_campaign_id(database, name))


def test_rf_gco_4_citizen_controller_describes_enrollments(seeded):
    assert _list(seeded, "Cicciano Solare") == [
        {
            "enrollment_date": "2026-11-21",
            "status": "ACTIVE",
            "package": "Impianto + batteria",
            "address": "Via Roma 10, 80033 Cicciano (NA)",
            "isee_band": "LOWER_MIDDLE",
        }
    ]


def test_rf_gco_4_no_personal_identifiers(seeded):
    result = _list(seeded, "Cicciano Solare")

    assert [set(item) for item in result] == [
        {"enrollment_date", "status", "package", "address", "isee_band"}
    ]
    for identifier in ("Giulia", "Esposito", "giulia@example.com"):
        assert identifier not in str(result)

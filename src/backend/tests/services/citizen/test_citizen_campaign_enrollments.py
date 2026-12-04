"""Issue #40: `CitizenController.list_campaign_enrollments` (RF_GCO_4) on the seed data (SQLite).

"Cicciano Solare" has ten enrollments. The latest is Giulia Esposito's, with the energy sheet of
her home in Cicciano, the package "Impianto + batteria" and the ISEE band `LOWER_MIDDLE`; the
other nine (issue #46) are of citizens without an ISEE band.
"""

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from models import Campaign, Enrollment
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


def _expected_order(database, name):
    """Return `(date, package, address)` of every enrollment of the campaign, read from the
    database and sorted as the DAO query sorts them: `enrollment_date`, then id, both
    descending ("latest first")."""
    campaign_id = database.session.query(Campaign).filter_by(name=name).one().id
    rows = database.session.query(Enrollment).filter_by(campaign_id=campaign_id).all()
    rows.sort(key=lambda row: (row.enrollment_date, row.id), reverse=True)
    return [
        (row.enrollment_date.isoformat(), row.package.name, row.energy_sheet.property.address)
        for row in rows
    ]


def test_rf_gco_4_citizen_controller_describes_enrollments(seeded):
    result = _list(seeded, "Cicciano Solare")

    assert len(result) == 10
    assert result[0] == {
        "enrollment_date": "2026-11-21",
        "status": "ACTIVE",
        "package": "Impianto + batteria",
        "address": "Via Roma 10, 80033 Cicciano (NA)",
        "isee_band": "LOWER_MIDDLE",
    }
    assert {item["isee_band"] for item in result[1:]} == {None}
    assert [
        (item["enrollment_date"], item["package"], item["address"]) for item in result
    ] == _expected_order(seeded, "Cicciano Solare")


def test_rf_gco_4_no_personal_identifiers(seeded):
    result = _list(seeded, "Cicciano Solare")

    assert [set(item) for item in result] == [
        {"enrollment_date", "status", "package", "address", "isee_band"}
    ] * 10
    for identifier in ("Giulia", "Esposito", "giulia@example.com"):
        assert identifier not in str(result)

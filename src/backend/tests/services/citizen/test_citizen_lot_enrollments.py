"""Issue #46: `CitizenController.list_campaign_enrollment_details` (RF_GCO_6) on the seed data.

"Cicciano Solare" has ten enrollments with an energy sheet, the latest Giulia's, of her home in
Cicciano; "Ottaviano Solare 2027" has 26 without an energy sheet, each in a lot.
"""

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from models import Campaign, Citizen, Enrollment, Lot
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.user.user_controller import UserController

KEYS = {
    "id",
    "enrollment_date",
    "status",
    "package_id",
    "package",
    "address",
    "lot_id",
    "latitude",
    "longitude",
    "system_size",
}


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _campaign_id(database, name):
    return database.session.query(Campaign).filter_by(name=name).one().id


def _details(database, name):
    controller = CitizenController(CitizenDAO(), UserController(UserDAO()))
    return controller.list_campaign_enrollment_details(_campaign_id(database, name))


def test_rf_gco_6_enrollment_details_of_an_enrollment_with_energy_sheet(seeded):
    giulia = seeded.session.query(Citizen).filter_by(email="giulia@example.com").one()
    enrollment = (
        seeded.session.query(Enrollment)
        .filter_by(campaign_id=_campaign_id(seeded, "Cicciano Solare"), citizen_id=giulia.id)
        .one()
    )

    result = _details(seeded, "Cicciano Solare")

    assert len(result) == 10
    assert result[:1] == [
        {
            "id": enrollment.id,
            "enrollment_date": "2026-11-21",
            "status": "ACTIVE",
            "package_id": enrollment.package_id,
            "package": "Impianto + batteria",
            "address": "Via Roma 10, 80033 Cicciano (NA)",
            "lot_id": None,
            "latitude": 40.9622,
            "longitude": 14.5378,
            "system_size": 2.5,
        }
    ]


def test_rf_gco_6_enrollment_details_without_energy_sheet_and_in_a_lot(seeded):
    result = _details(seeded, "Ottaviano Solare 2027")

    assert len(result) == 26
    assert {(item["address"], item["latitude"], item["longitude"]) for item in result} == {
        ("", None, None)
    }
    assert {item["system_size"] for item in result} == {None}
    lot_ids = {lot.id for lot in seeded.session.query(Lot)}
    assert {item["lot_id"] for item in result} == lot_ids


def test_rf_gco_6_enrollment_details_have_no_personal_data(seeded):
    result = _details(seeded, "Cicciano Solare")

    assert [set(item) for item in result] == [KEYS] * 10
    for identifier in ("Giulia", "Esposito", "giulia@example.com", "LOWER_MIDDLE"):
        assert identifier not in str(result)

"""Issue #39, part 2: energy sheets and enrollments in `CitizenDAO` (SQLite, seed data)."""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.citizen_dao import CitizenDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Campaign, Citizen, EnergySheet, Enrollment, EnrollmentStatus, Package
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _one(database, model, **filters):
    return database.session.query(model).filter_by(**filters).one()


def _giulia(database):
    return _one(database, Citizen, email="giulia@example.com")


def _new_enrollment(database, campaign_name="Battipaglia Sole"):
    giulia = _giulia(database)
    return Enrollment(
        enrollment_date=datetime.date(2026, 12, 3),
        status=EnrollmentStatus.ACTIVE,
        citizen_id=giulia.id,
        campaign_id=_one(database, Campaign, name=campaign_name).id,
        package_id=_one(database, Package, name="Solo impianto").id,
        energy_sheet_id=_one(database, EnergySheet, citizen_id=giulia.id).id,
    )


def test_rf_gci_5_list_energy_sheets_with_their_property(seeded):
    giulia_id = _giulia(seeded).id
    seeded.session.expunge_all()

    [sheet] = CitizenDAO().list_energy_sheets(giulia_id)

    assert sheet.system_size == 2.5
    assert sheet.property.address == "Via Roma 10, 80033 Cicciano (NA)"
    assert sheet.property.municipality.name == "Cicciano"


def test_rf_gci_5_list_energy_sheets_of_another_citizen_is_empty(seeded):
    member = _one(seeded, Citizen, email="aderente01@example.com")

    assert CitizenDAO().list_energy_sheets(member.id) == []


def test_rf_gci_5_enrollment_exists_only_for_active_ones_of_that_campaign(seeded):
    giulia = _giulia(seeded)
    sheet = _one(seeded, EnergySheet, citizen_id=giulia.id)
    cicciano = _one(seeded, Campaign, name="Cicciano Solare")
    ottaviano = _one(seeded, Campaign, name="Ottaviano Solare 2027")
    dao = CitizenDAO()

    assert dao.enrollment_exists(sheet.id, cicciano.id) is True
    assert dao.enrollment_exists(sheet.id, ottaviano.id) is False

    _one(seeded, Enrollment, energy_sheet_id=sheet.id).status = EnrollmentStatus.WITHDRAWN
    seeded.session.commit()
    assert dao.enrollment_exists(sheet.id, cicciano.id) is False


def test_rf_gci_5_save_enrollment(seeded):
    enrollment = CitizenDAO().save_enrollment(_new_enrollment(seeded))

    seeded.session.expire_all()
    saved = seeded.session.get(Enrollment, enrollment.id)
    assert saved.campaign.name == "Battipaglia Sole"
    assert saved.package.name == "Solo impianto"
    assert saved.status is EnrollmentStatus.ACTIVE
    assert saved.lot_id is None


def test_rf_gci_5_refused_enrollment_saves_nothing(seeded, mocker):
    before = seeded.session.query(Enrollment).count()
    enrollment = _new_enrollment(seeded)
    mocker.patch.object(
        seeded.session, "commit", side_effect=OperationalError("INSERT", {}, Exception("lost"))
    )

    with pytest.raises(DataPersistenceError):
        CitizenDAO().save_enrollment(enrollment)

    mocker.stopall()
    assert seeded.session.query(Enrollment).count() == before


def test_rf_gci_5_list_enrollments_latest_first(seeded):
    CitizenDAO().save_enrollment(_new_enrollment(seeded))
    giulia_id = _giulia(seeded).id
    seeded.session.expunge_all()

    enrollments = CitizenDAO().list_enrollments(giulia_id)

    assert [(item.campaign.name, item.package.name) for item in enrollments] == [
        ("Battipaglia Sole", "Solo impianto"),
        ("Cicciano Solare", "Impianto + batteria"),
    ]


@pytest.mark.parametrize(
    "read",
    [
        lambda: CitizenDAO().list_energy_sheets(1),
        lambda: CitizenDAO().enrollment_exists(1, 1),
        lambda: CitizenDAO().list_enrollments(1),
    ],
    ids=["energy-sheets", "enrollment-exists", "enrollments"],
)
def test_rf_gci_5_database_error_is_a_connection_error(seeded, read):
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))
    with (
        patch.object(seeded.session, "scalars", side_effect=error),
        patch.object(seeded.session, "execute", side_effect=error),
        pytest.raises(DatabaseConnectionError),
    ):
        read()

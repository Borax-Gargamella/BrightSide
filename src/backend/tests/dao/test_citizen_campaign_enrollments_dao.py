"""Issue #40: `CitizenDAO.list_campaign_enrollments` (RF_GCO_4) on the seed data (SQLite).

"Cicciano Solare" has ten enrollments: Giulia's, the latest, and nine of other citizens (issue
#46), each with an energy sheet; "Ottaviano Solare 2027"
has the 26 enrollments of the lot members, without energy sheets; "Battipaglia Sole" has none.
"""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.citizen_dao import CitizenDAO
from errors import DatabaseConnectionError
from models import Campaign, Citizen, Enrollment, EnrollmentStatus, IseeBand, Package
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _one(database, model, **filters):
    return database.session.query(model).filter_by(**filters).one()


def _campaign_id(database, name):
    return _one(database, Campaign, name=name).id


def test_rf_gco_4_dao_lists_campaign_enrollments_with_relations(seeded):
    campaign_id = _campaign_id(seeded, "Cicciano Solare")
    seeded.session.expunge_all()

    enrollments = CitizenDAO().list_campaign_enrollments(campaign_id)

    seeded.session.expunge_all()
    assert len(enrollments) == 10
    enrollment = enrollments[0]
    assert enrollment.citizen.email == "giulia@example.com"
    assert enrollment.enrollment_date == datetime.date(2026, 11, 21)
    assert enrollment.status is EnrollmentStatus.ACTIVE
    assert enrollment.package.name == "Impianto + batteria"
    assert enrollment.citizen.isee_band is IseeBand.LOWER_MIDDLE
    assert enrollment.energy_sheet.property.address == "Via Roma 10, 80033 Cicciano (NA)"


def test_rf_gco_4_dao_includes_withdrawn_latest_first(seeded):
    campaign_id = _campaign_id(seeded, "Cicciano Solare")
    citizen_id = _one(seeded, Citizen, email="aderente01@example.com").id
    package_id = _one(seeded, Package, name="Solo impianto").id
    giulia_id = _one(seeded, Citizen, email="giulia@example.com").id
    seed_enrollment_id = _one(seeded, Enrollment, campaign_id=campaign_id, citizen_id=giulia_id).id
    later = [
        Enrollment(
            enrollment_date=datetime.date(2026, 11, 25),
            status=status,
            citizen_id=citizen_id,
            campaign_id=campaign_id,
            package_id=package_id,
        )
        for status in (EnrollmentStatus.WITHDRAWN, EnrollmentStatus.ACTIVE)
    ]
    seeded.session.add_all(later)
    seeded.session.commit()
    withdrawn_id, active_id = (item.id for item in later)
    seeded.session.expunge_all()

    enrollments = CitizenDAO().list_campaign_enrollments(campaign_id)

    assert len(enrollments) == 12
    assert [(item.id, item.status) for item in enrollments[:3]] == [
        (active_id, EnrollmentStatus.ACTIVE),
        (withdrawn_id, EnrollmentStatus.WITHDRAWN),
        (seed_enrollment_id, EnrollmentStatus.ACTIVE),
    ]
    # The whole list, not only the first three: `enrollment_date`, then id, both descending.
    all_ids = {
        row.id for row in seeded.session.query(Enrollment).filter_by(campaign_id=campaign_id)
    }
    order = [(item.enrollment_date, item.id) for item in enrollments]
    assert {item.id for item in enrollments} == all_ids
    assert order == sorted(order, reverse=True)


def test_rf_gco_4_dao_keeps_enrollments_without_energy_sheet(seeded):
    campaign_id = _campaign_id(seeded, "Ottaviano Solare 2027")
    seeded.session.expunge_all()

    enrollments = CitizenDAO().list_campaign_enrollments(campaign_id)

    seeded.session.expunge_all()
    assert len(enrollments) == 26
    assert all(item.energy_sheet is None for item in enrollments)
    assert all(
        item.package.name in {"Solo impianto", "Impianto + batteria"} for item in enrollments
    )
    keys = [(item.enrollment_date, item.id) for item in enrollments]
    assert keys == sorted(keys, reverse=True)


def test_rf_gco_4_dao_empty_campaign(seeded):
    campaign_id = _campaign_id(seeded, "Battipaglia Sole")

    assert CitizenDAO().list_campaign_enrollments(campaign_id) == []


def test_rf_gco_4_dao_database_error_is_a_connection_error(seeded):
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))
    with (
        patch.object(seeded.session, "scalars", side_effect=error),
        pytest.raises(DatabaseConnectionError),
    ):
        CitizenDAO().list_campaign_enrollments(1)

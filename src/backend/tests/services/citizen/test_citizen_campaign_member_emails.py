"""Issue #75: `CitizenController.list_campaign_member_emails` (RF_GCO_3) on the seed data.

"Cicciano Solare" has ten active enrollments: Giulia's (the latest) and those of the citizens
"aderente27@example.com" to "aderente35@example.com". "Nola Energia 2027" has none.
"""

import datetime

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from models import Campaign, Citizen, Enrollment, EnrollmentStatus
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.user.user_controller import UserController


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _campaign(database, name):
    return database.session.query(Campaign).filter_by(name=name).one()


def _emails(name, database):
    controller = CitizenController(CitizenDAO(), UserController(UserDAO()))
    return controller.list_campaign_member_emails(_campaign(database, name).id)


def _active_emails(database, campaign_id):
    """The e-mails of the active enrollments, read from the database, latest first."""
    rows = database.session.query(Enrollment).filter_by(campaign_id=campaign_id).all()
    rows.sort(key=lambda row: (row.enrollment_date, row.id), reverse=True)
    return [row.citizen.email for row in rows if row.status is EnrollmentStatus.ACTIVE]


def test_rf_gco_3_member_emails_are_the_distinct_active_ones(seeded):
    campaign = _campaign(seeded, "Cicciano Solare")
    giulia = seeded.session.query(Citizen).filter_by(email="giulia@example.com").one()
    withdrawn = _active_emails(seeded, campaign.id)[-1]
    seeded.session.query(Enrollment).filter(
        Enrollment.campaign_id == campaign.id,
        Enrollment.citizen.has(Citizen.email == withdrawn),
    ).one().status = EnrollmentStatus.WITHDRAWN
    # A second active enrollment of Giulia in the same campaign, with another package.
    first = seeded.session.query(Enrollment).filter_by(citizen_id=giulia.id).one()
    seeded.session.add(
        Enrollment(
            enrollment_date=datetime.date(2026, 11, 1),
            status=EnrollmentStatus.ACTIVE,
            citizen=giulia,
            campaign=campaign,
            package=next(item for item in campaign.packages if item.id != first.package_id),
        )
    )
    seeded.session.commit()

    emails = _emails("Cicciano Solare", seeded)

    assert emails[0] == "giulia@example.com"
    assert emails.count("giulia@example.com") == 1
    assert withdrawn not in emails
    assert len(emails) == 9
    assert emails == list(dict.fromkeys(_active_emails(seeded, campaign.id)))


def test_rf_gco_3_member_emails_of_a_campaign_without_enrollments_are_empty(seeded):
    assert _emails("Nola Energia 2027", seeded) == []


def test_rf_gco_3_member_emails_are_read_only_for_that_campaign(mocker):
    dao = mocker.Mock()
    dao.list_campaign_enrollments.return_value = []
    controller = CitizenController(
        dao,
        mocker.Mock(),
        region_controller=mocker.Mock(),
        map_service=mocker.Mock(),
        municipality_controller=mocker.Mock(),
        plant_service=mocker.Mock(),
    )

    assert controller.list_campaign_member_emails(7) == []
    dao.list_campaign_enrollments.assert_called_once_with(7)

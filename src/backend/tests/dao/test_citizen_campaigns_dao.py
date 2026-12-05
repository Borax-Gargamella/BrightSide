"""Issue #39, part 1: the reads of the citizen's campaigns in the DAOs (SQLite, seed data)."""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.citizen_dao import CitizenDAO
from dao.municipality_dao import MunicipalityDAO
from errors import DatabaseConnectionError
from models import (
    Campaign,
    CampaignStatus,
    Citizen,
    Credentials,
    Enrollment,
    EnrollmentStatus,
    Municipality,
    Package,
    Property,
    Role,
)
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _one(database, model, **filters):
    return database.session.query(model).filter_by(**filters).one()


def _citizen_with_properties(database, *municipalities):
    citizen = Citizen(
        first_name="Anna",
        last_name="Bianchi",
        email="anna@example.com",
        credentials=Credentials(username="anna@example.com", password_hash="x", role=Role.CITIZEN),
    )
    database.session.add(citizen)
    for index, municipality in enumerate(municipalities):
        database.session.add(
            Property(address=f"Via Prova {index}", citizen=citizen, municipality=municipality)
        )
    database.session.commit()
    return citizen.id


def test_rf_gci_4_municipalities_are_those_of_the_properties(seeded):
    giulia = _one(seeded, Citizen, email="giulia@example.com")
    cicciano = _one(seeded, Municipality, name="Cicciano")

    assert CitizenDAO().list_municipality_ids(giulia.id) == [cicciano.id]


def test_rf_gci_4_each_municipality_once_and_properties_without_one_left_out(seeded):
    cicciano = _one(seeded, Municipality, name="Cicciano")
    nola = _one(seeded, Municipality, name="Nola")
    citizen_id = _citizen_with_properties(seeded, nola, cicciano, nola, None)

    assert CitizenDAO().list_municipality_ids(citizen_id) == sorted([cicciano.id, nola.id])


def test_rf_gci_4_citizen_without_properties_has_no_municipality(seeded):
    citizen_id = _citizen_with_properties(seeded)

    assert CitizenDAO().list_municipality_ids(citizen_id) == []


def test_rf_gci_4_count_campaign_enrollments_counts_the_active_ones(seeded):
    cicciano_solare = _one(seeded, Campaign, name="Cicciano Solare")
    ottaviano = _one(seeded, Campaign, name="Ottaviano Solare 2027")
    battipaglia = _one(seeded, Campaign, name="Battipaglia Sole")
    withdrawn = seeded.session.query(Enrollment).filter_by(campaign_id=ottaviano.id).first()
    withdrawn.status = EnrollmentStatus.WITHDRAWN
    seeded.session.commit()

    counts = CitizenDAO().count_campaign_enrollments(
        [cicciano_solare.id, ottaviano.id, battipaglia.id]
    )

    assert counts == {cicciano_solare.id: 10, ottaviano.id: 25}


def test_rf_gci_4_list_open_campaigns_of_a_municipality(seeded):
    cicciano = _one(seeded, Municipality, name="Cicciano")
    solo = _one(seeded, Package, name="Solo impianto")
    later = Campaign(
        name="A Cicciano dopo",
        opening_date=datetime.date(2026, 11, 1),
        closing_date=datetime.date(2027, 6, 30),
        min_enrollments=5,
        status=CampaignStatus.OPEN,
        municipality=cicciano,
        packages=[solo],
    )
    scheduled = Campaign(
        name="Cicciano Programmata",
        opening_date=datetime.date(2027, 2, 1),
        closing_date=datetime.date(2027, 3, 1),
        min_enrollments=5,
        status=CampaignStatus.SCHEDULED,
        municipality=cicciano,
    )
    seeded.session.add_all([later, scheduled])
    seeded.session.commit()
    cicciano_id = cicciano.id
    seeded.session.expunge_all()

    campaigns = MunicipalityDAO().list_open_campaigns(cicciano_id)

    assert [campaign.name for campaign in campaigns] == ["Cicciano Solare", "A Cicciano dopo"]
    assert campaigns[0].municipality.name == "Cicciano"
    assert sorted(package.name for package in campaigns[0].packages) == [
        "Impianto + batteria",
        "Solo impianto",
    ]


def test_rf_gci_4_get_campaign_loads_the_packages(seeded):
    campaign_id = _one(seeded, Campaign, name="Battipaglia Sole").id
    seeded.session.expunge_all()

    campaign = MunicipalityDAO().get_campaign(campaign_id)

    assert [package.name for package in campaign.packages] == ["Solo impianto"]
    assert campaign.municipality.name == "Battipaglia"


@pytest.mark.parametrize(
    "read",
    [
        lambda: CitizenDAO().list_municipality_ids(1),
        lambda: CitizenDAO().count_campaign_enrollments([1]),
        lambda: MunicipalityDAO().list_open_campaigns(1),
    ],
    ids=["municipalities", "enrollment-counts", "open-campaigns"],
)
def test_rf_gci_4_database_error_is_a_connection_error(seeded, read):
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))
    with (
        patch.object(seeded.session, "scalar", side_effect=error),
        patch.object(seeded.session, "scalars", side_effect=error),
        patch.object(seeded.session, "execute", side_effect=error),
        pytest.raises(DatabaseConnectionError),
    ):
        read()

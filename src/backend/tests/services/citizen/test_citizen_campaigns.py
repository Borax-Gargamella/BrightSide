"""Issue #39, part 1: `CitizenController.list_campaigns` and `get_campaign` (RF_GCI_4).

On the seed data (SQLite). The date of today is fixed at 3 December 2026. A citizen sees
the campaigns of the municipalities where they own a property (PMs, 02/12/2026).
"""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from errors import DatabaseConnectionError, ForbiddenError
from models import (
    Campaign,
    CampaignStatus,
    Citizen,
    Credentials,
    Municipality,
    Package,
    Property,
    Role,
)
from seed import seed_database
from services.citizen.citizen_controller import (
    CAMPAIGN_NOT_AVAILABLE_MESSAGE,
    CAMPAIGN_NOT_OPEN_MESSAGE,
    CitizenController,
)
from services.user.user_controller import UserController

TODAY = datetime.date(2026, 12, 3)


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def controller_on(today=TODAY):
    return CitizenController(CitizenDAO(), UserController(UserDAO()), clock=lambda: today)


def _one(database, model, **filters):
    return database.session.query(model).filter_by(**filters).one()


def _giulia(database):
    return _one(database, Citizen, email="giulia@example.com").id


def _citizen_with_properties(database, *names):
    citizen = Citizen(
        first_name="Anna",
        last_name="Bianchi",
        email="anna@example.com",
        credentials=Credentials(username="anna@example.com", password_hash="x", role=Role.CITIZEN),
    )
    database.session.add(citizen)
    for name in names:
        municipality = _one(database, Municipality, name=name)
        database.session.add(
            Property(address=f"Via Roma 1, {name}", citizen=citizen, municipality=municipality)
        )
    database.session.commit()
    return citizen.id


def _campaign(database, name, municipality, status, opening_date, closing_date):
    campaign = Campaign(
        name=name,
        opening_date=opening_date,
        closing_date=closing_date,
        min_enrollments=10,
        status=status,
        municipality=_one(database, Municipality, name=municipality),
        packages=[_one(database, Package, name="Solo impianto")],
    )
    database.session.add(campaign)
    database.session.commit()
    return campaign.id


def test_rf_gci_4_citizen_sees_the_open_campaigns_of_their_municipality(seeded):
    campaigns = controller_on().list_campaigns(_giulia(seeded))

    solo = _one(seeded, Package, name="Solo impianto")
    battery = _one(seeded, Package, name="Impianto + batteria")
    assert campaigns == [
        {
            "id": _one(seeded, Campaign, name="Cicciano Solare").id,
            "name": "Cicciano Solare",
            "municipality_id": _one(seeded, Municipality, name="Cicciano").id,
            "municipality": "Cicciano",
            "province": "NA",
            "opening_date": "2026-11-01",
            "closing_date": "2027-01-31",
            "min_enrollments": 50,
            "enrollment_count": 10,
            "status": "OPEN",
            "packages": [
                {"id": solo.id, "name": solo.name, "description": solo.description},
                {"id": battery.id, "name": battery.name, "description": battery.description},
            ],
        }
    ]


def test_rf_gci_4_citizen_without_property_in_cicciano_does_not_see_its_campaigns(seeded):
    citizen_id = _citizen_with_properties(seeded, "Ottaviano")

    campaigns = controller_on().list_campaigns(citizen_id)

    assert [campaign["name"] for campaign in campaigns] == ["Ottaviano Solare 2027"]
    assert campaigns[0]["enrollment_count"] == 26


def test_rf_gci_4_citizen_with_properties_in_two_municipalities_sees_both(seeded):
    citizen_id = _citizen_with_properties(seeded, "Battipaglia", "Cicciano")

    campaigns = controller_on().list_campaigns(citizen_id)

    # By closing date: Cicciano Solare 31/01/2027, Battipaglia Sole 15/02/2027.
    assert [campaign["name"] for campaign in campaigns] == ["Cicciano Solare", "Battipaglia Sole"]


def test_rf_gci_4_citizen_without_properties_sees_no_campaign(seeded):
    assert controller_on().list_campaigns(_citizen_with_properties(seeded)) == []


def test_rf_gci_4_only_open_campaigns_are_listed(seeded):
    citizen_id = _citizen_with_properties(seeded, "Nola")
    _campaign(
        seeded,
        "Nola Annullata",
        "Nola",
        CampaignStatus.CANCELLED,
        datetime.date(2026, 11, 1),
        datetime.date(2027, 1, 31),
    )

    # "Nola Energia 2027" is scheduled from 01/03/2027.
    assert controller_on().list_campaigns(citizen_id) == []


def test_rf_gci_4_statuses_are_brought_up_to_date_before_the_list(seeded):
    citizen_id = _citizen_with_properties(seeded, "Nola")

    on_opening_day = controller_on(datetime.date(2027, 3, 1)).list_campaigns(citizen_id)
    after_closing = controller_on(datetime.date(2027, 4, 1)).list_campaigns(citizen_id)

    assert [campaign["name"] for campaign in on_opening_day] == ["Nola Energia 2027"]
    assert on_opening_day[0]["status"] == "OPEN"
    assert after_closing == []
    assert _one(seeded, Campaign, name="Nola Energia 2027").status is CampaignStatus.CLOSED


def test_rf_gci_4_get_campaign_of_the_citizen(seeded):
    campaign_id = _one(seeded, Campaign, name="Cicciano Solare").id

    campaign = controller_on().get_campaign(_giulia(seeded), campaign_id)

    assert campaign == controller_on().list_campaigns(_giulia(seeded))[0]


def test_rf_gci_4_get_campaign_of_another_municipality_is_forbidden(seeded):
    campaign_id = _one(seeded, Campaign, name="Ottaviano Solare 2027").id

    with pytest.raises(ForbiddenError) as error:
        controller_on().get_campaign(_giulia(seeded), campaign_id)

    assert error.value.message == CAMPAIGN_NOT_AVAILABLE_MESSAGE


def test_rf_gci_4_get_campaign_that_does_not_exist_is_forbidden(seeded):
    with pytest.raises(ForbiddenError) as error:
        controller_on().get_campaign(_giulia(seeded), 9999)

    assert error.value.message == CAMPAIGN_NOT_AVAILABLE_MESSAGE


@pytest.mark.parametrize("status", [CampaignStatus.SCHEDULED, CampaignStatus.CANCELLED])
def test_rf_gci_4_get_campaign_not_open_is_forbidden(seeded, status):
    campaign_id = _campaign(
        seeded,
        "Cicciano Futura",
        "Cicciano",
        status,
        datetime.date(2027, 5, 1),
        datetime.date(2027, 6, 30),
    )

    with pytest.raises(ForbiddenError) as error:
        controller_on().get_campaign(_giulia(seeded), campaign_id)

    assert error.value.message == CAMPAIGN_NOT_OPEN_MESSAGE


def test_rf_gci_4_campaign_closed_while_reading_is_still_shown(seeded):
    campaign_id = _one(seeded, Campaign, name="Cicciano Solare").id

    campaign = controller_on(datetime.date(2027, 2, 1)).get_campaign(_giulia(seeded), campaign_id)

    assert campaign["status"] == "CLOSED"


def test_rf_gci_4_unreachable_database_gives_connection_error(seeded):
    citizen_id = _giulia(seeded)
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))
    with (
        patch.object(seeded.session, "scalar", side_effect=error),
        patch.object(seeded.session, "scalars", side_effect=error),
        patch.object(seeded.session, "execute", side_effect=error),
        pytest.raises(DatabaseConnectionError),
    ):
        controller_on().list_campaigns(citizen_id)

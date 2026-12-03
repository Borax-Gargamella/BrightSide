"""Issue #39, part 1: `MunicipalityController.update_status` follows SCD_GCO_1 (SQLite).

Every transition of the statechart that depends on the date, and the statuses that never
change. The date of today is fixed at 3 December 2026.
"""

import datetime

import pytest

from models import Campaign, CampaignStatus, Municipality
from seed import seed_database
from services.municipality.municipality_controller import MunicipalityController

TODAY = datetime.date(2026, 12, 3)
DAY = datetime.timedelta(days=1)


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _campaign(database, status, opening_date, closing_date):
    cicciano = database.session.query(Municipality).filter_by(name="Cicciano").one()
    campaign = Campaign(
        name=f"Prova {status.name}",
        opening_date=opening_date,
        closing_date=closing_date,
        min_enrollments=10,
        status=status,
        municipality=cicciano,
    )
    database.session.add(campaign)
    database.session.commit()
    return campaign.id


def _status_after_update(database, campaign_id):
    MunicipalityController.default(lambda: TODAY).update_status()
    database.session.expire_all()
    return database.session.get(Campaign, campaign_id).status


@pytest.mark.parametrize(
    ("status", "opening_date", "closing_date", "expected"),
    [
        # SCHEDULED -> OPEN on the opening date, and later if the day was missed.
        (CampaignStatus.SCHEDULED, TODAY, TODAY + 30 * DAY, CampaignStatus.OPEN),
        (CampaignStatus.SCHEDULED, TODAY - 2 * DAY, TODAY + 30 * DAY, CampaignStatus.OPEN),
        # OPEN -> CLOSED the day after the closing date.
        (CampaignStatus.OPEN, TODAY - 30 * DAY, TODAY - DAY, CampaignStatus.CLOSED),
        # SCHEDULED -> CLOSED when the whole period has passed.
        (CampaignStatus.SCHEDULED, TODAY - 30 * DAY, TODAY - DAY, CampaignStatus.CLOSED),
    ],
    ids=["scheduled-opens-today", "scheduled-opens-late", "open-closes", "scheduled-closes"],
)
def test_rf_gci_4_update_status_applies_each_transition(
    seeded, status, opening_date, closing_date, expected
):
    campaign_id = _campaign(seeded, status, opening_date, closing_date)

    assert _status_after_update(seeded, campaign_id) is expected


@pytest.mark.parametrize(
    ("status", "opening_date", "closing_date"),
    [
        # SCHEDULED until the opening date.
        (CampaignStatus.SCHEDULED, TODAY + DAY, TODAY + 30 * DAY),
        # OPEN until the closing date, included.
        (CampaignStatus.OPEN, TODAY - 30 * DAY, TODAY),
        # CANCELLED and CLOSED are final, whatever the dates.
        (CampaignStatus.CANCELLED, TODAY - 30 * DAY, TODAY + 30 * DAY),
        (CampaignStatus.CANCELLED, TODAY - 30 * DAY, TODAY - DAY),
        (CampaignStatus.CLOSED, TODAY - 30 * DAY, TODAY + 30 * DAY),
    ],
    ids=[
        "scheduled-before-opening",
        "open-on-closing-date",
        "cancelled-in-period",
        "cancelled-after-period",
        "closed-in-period",
    ],
)
def test_rf_gci_4_update_status_keeps_the_statuses_that_do_not_change(
    seeded, status, opening_date, closing_date
):
    campaign_id = _campaign(seeded, status, opening_date, closing_date)

    assert _status_after_update(seeded, campaign_id) is status

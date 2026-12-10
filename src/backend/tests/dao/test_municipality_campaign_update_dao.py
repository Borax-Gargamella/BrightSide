"""Issue #75: `MunicipalityDAO.update_campaign` (RF_GCO_2) on the seed data (SQLite).

"Nola Energia 2027" is scheduled and admits both packages; "Cicciano Solare" is open.
"""

import datetime

import pytest
from sqlalchemy import update

from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import CAMPAIGN_NOT_EDITABLE_MESSAGE
from errors import ConflictError, DataPersistenceError
from models import Campaign, CampaignStatus, Package
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _campaign_id(database, name="Nola Energia 2027"):
    return database.session.query(Campaign).filter_by(name=name).one().id


def _package_id(database, name):
    return database.session.query(Package).filter_by(name=name).one().id


def _stored(database, campaign_id):
    database.session.expire_all()
    return database.session.get(Campaign, campaign_id)


def test_rf_gco_2_dao_update_campaign_replaces_the_packages(seeded):
    dao = MunicipalityDAO()
    campaign = dao.get_campaign(_campaign_id(seeded))
    battery = _package_id(seeded, "Impianto + batteria")
    campaign.name = "Nola Energia 2028"
    campaign.min_enrollments = 60

    dao.update_campaign(campaign, [battery])

    saved = _stored(seeded, campaign.id)
    assert (saved.name, saved.min_enrollments) == ("Nola Energia 2028", 60)
    assert [package.id for package in saved.packages] == [battery]


def test_rf_gco_2_dao_update_campaign_keeps_the_packages_without_ids(seeded):
    dao = MunicipalityDAO()
    campaign = dao.get_campaign(_campaign_id(seeded, "Cicciano Solare"))
    before = sorted(package.id for package in campaign.packages)
    campaign.closing_date = datetime.date(2027, 2, 28)

    dao.update_campaign(campaign, None)

    saved = _stored(seeded, campaign.id)
    assert saved.closing_date == datetime.date(2027, 2, 28)
    assert sorted(package.id for package in saved.packages) == before


@pytest.mark.parametrize("stored", [CampaignStatus.CANCELLED, CampaignStatus.CLOSED])
def test_rf_gco_2_dao_update_campaign_refuses_a_campaign_cancelled_meanwhile(seeded, stored):
    dao = MunicipalityDAO()
    campaign_id = _campaign_id(seeded)
    campaign = dao.get_campaign(campaign_id)
    # Another request cancels or closes the campaign after the caller's checks.
    seeded.session.execute(
        update(Campaign)
        .where(Campaign.id == campaign_id)
        .values(status=stored)
        .execution_options(synchronize_session=False)
    )
    seeded.session.commit()
    # Every read before the changes: a query would autoflush them.
    solo = _package_id(seeded, "Solo impianto")
    campaign.status = CampaignStatus.SCHEDULED
    campaign.name = "Nola Energia 2028"

    with pytest.raises(ConflictError) as raised:
        dao.update_campaign(campaign, [solo])

    assert raised.value.message == CAMPAIGN_NOT_EDITABLE_MESSAGE
    saved = _stored(seeded, campaign_id)
    assert (saved.name, saved.status) == ("Nola Energia 2027", stored)
    assert len(saved.packages) == 2


def test_rf_gco_2_dao_update_campaign_with_a_removed_package_saves_nothing(seeded):
    dao = MunicipalityDAO()
    campaign = dao.get_campaign(_campaign_id(seeded))
    solo = _package_id(seeded, "Solo impianto")
    campaign.name = "Nola Energia 2028"

    with pytest.raises(DataPersistenceError):
        dao.update_campaign(campaign, [solo, 999999])

    saved = _stored(seeded, campaign.id)
    assert saved.name == "Nola Energia 2027"
    assert len(saved.packages) == 2

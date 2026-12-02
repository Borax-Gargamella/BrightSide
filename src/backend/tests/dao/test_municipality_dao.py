"""Issue #14: campaign methods of `MunicipalityDAO` on the seed data (SQLite)."""

import datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from dao.municipality_dao import MunicipalityDAO
from errors import DataPersistenceError
from models import Campaign, CampaignStatus, Municipality, Package
from models.associations import campaign_package
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _municipality(name):
    return Municipality.query.filter_by(name=name).one()


def _package_ids(*names):
    return [Package.query.filter_by(name=name).one().id for name in names]


def _data(**changes):
    data = {
        "name": "Cicciano Solare 2027",
        "opening_date": datetime.date(2027, 1, 10),
        "closing_date": datetime.date(2027, 2, 28),
        "min_enrollments": 40,
        "package_ids": _package_ids("Solo impianto"),
    }
    return data | changes


def _count(database, table_or_model):
    return database.session.scalar(select(func.count()).select_from(table_or_model))


def test_get_available_packages_returns_every_package_by_id(seeded):
    packages = MunicipalityDAO().get_available_packages()

    assert [package.name for package in packages] == ["Solo impianto", "Impianto + batteria"]
    assert [package.id for package in packages] == sorted(package.id for package in packages)


def test_save_campaign_saves_the_campaign_with_its_packages(seeded):
    cicciano = _municipality("Cicciano")
    ids = _package_ids("Solo impianto", "Impianto + batteria")

    campaign = MunicipalityDAO().save_campaign(
        _data(package_ids=ids), CampaignStatus.SCHEDULED, cicciano
    )

    seeded.session.expire_all()
    saved = seeded.session.get(Campaign, campaign.id)
    assert saved.name == "Cicciano Solare 2027"
    assert saved.opening_date == datetime.date(2027, 1, 10)
    assert saved.closing_date == datetime.date(2027, 2, 28)
    assert saved.min_enrollments == 40
    assert saved.status is CampaignStatus.SCHEDULED
    assert saved.municipality_id == cicciano.id
    assert sorted(package.id for package in saved.packages) == sorted(ids)


def test_save_campaign_rolls_back_every_row_when_the_commit_fails(seeded, mocker):
    campaigns, links = _count(seeded, Campaign), _count(seeded, campaign_package)
    cicciano = _municipality("Cicciano")
    mocker.patch.object(
        seeded.session,
        "commit",
        side_effect=OperationalError("COMMIT", {}, Exception("connection lost")),
    )

    with pytest.raises(DataPersistenceError):
        MunicipalityDAO().save_campaign(_data(), CampaignStatus.SCHEDULED, cicciano)

    mocker.stopall()
    assert _count(seeded, Campaign) == campaigns
    assert _count(seeded, campaign_package) == links


def test_save_campaign_with_a_package_no_longer_in_the_database_saves_nothing(seeded):
    campaigns, links = _count(seeded, Campaign), _count(seeded, campaign_package)
    cicciano = _municipality("Cicciano")
    ids = _package_ids("Solo impianto") + [9999]

    with pytest.raises(DataPersistenceError):
        MunicipalityDAO().save_campaign(_data(package_ids=ids), CampaignStatus.SCHEDULED, cicciano)

    assert _count(seeded, Campaign) == campaigns
    assert _count(seeded, campaign_package) == links


def test_list_campaigns_returns_only_the_municipality_campaigns_latest_first(seeded):
    dao = MunicipalityDAO()
    cicciano = _municipality("Cicciano")
    dao.save_campaign(_data(), CampaignStatus.SCHEDULED, cicciano)

    campaigns = dao.list_campaigns(cicciano.id)

    assert [campaign.name for campaign in campaigns] == ["Cicciano Solare 2027", "Cicciano Solare"]
    assert [package.name for package in campaigns[1].packages] == [
        "Solo impianto",
        "Impianto + batteria",
    ]


def test_list_campaigns_of_a_municipality_without_campaigns_is_empty(seeded):
    assert MunicipalityDAO().list_campaigns(9999) == []


def test_update_campaign_statuses_follows_the_statechart(seeded):
    dao = MunicipalityDAO()
    cicciano = _municipality("Cicciano")
    dates = {
        "starts_today": (datetime.date(2027, 1, 10), datetime.date(2027, 2, 28)),
        "starts_later": (datetime.date(2027, 1, 11), datetime.date(2027, 2, 28)),
        "already_over": (datetime.date(2026, 12, 1), datetime.date(2027, 1, 9)),
        "open_ends_today": (datetime.date(2026, 12, 1), datetime.date(2027, 1, 10)),
    }
    statuses = {
        "starts_today": CampaignStatus.SCHEDULED,
        "starts_later": CampaignStatus.SCHEDULED,
        "already_over": CampaignStatus.SCHEDULED,
        "open_ends_today": CampaignStatus.OPEN,
    }
    ids = {}
    for name, (opening, closing) in dates.items():
        campaign = dao.save_campaign(
            _data(name=name, opening_date=opening, closing_date=closing),
            statuses[name],
            cicciano,
        )
        ids[name] = campaign.id
    cancelled = dao.save_campaign(
        _data(
            name="cancelled",
            opening_date=datetime.date(2026, 12, 1),
            closing_date=datetime.date(2026, 12, 2),
        ),
        CampaignStatus.CANCELLED,
        cicciano,
    )

    changed = dao.update_campaign_statuses(datetime.date(2027, 1, 10))

    seeded.session.expire_all()

    def status(campaign_id):
        return seeded.session.get(Campaign, campaign_id).status

    assert status(ids["starts_today"]) is CampaignStatus.OPEN
    assert status(ids["starts_later"]) is CampaignStatus.SCHEDULED
    assert status(ids["already_over"]) is CampaignStatus.CLOSED
    assert status(ids["open_ends_today"]) is CampaignStatus.OPEN
    assert status(cancelled.id) is CampaignStatus.CANCELLED
    assert changed == 2


def test_update_campaign_statuses_closes_the_seed_campaigns_after_their_closing_date(seeded):
    changed = MunicipalityDAO().update_campaign_statuses(datetime.date(2027, 4, 1))

    seeded.session.expire_all()
    assert changed == 4
    assert {campaign.status for campaign in Campaign.query.all()} == {CampaignStatus.CLOSED}

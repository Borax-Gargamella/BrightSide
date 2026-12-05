"""Issue #14: `MunicipalityController`, `CampaignStatusManager` and the Rome clock."""

import datetime
from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.municipality_dao_interface import MunicipalityDAOInterface
from errors import DataPersistenceError, InvalidDataError, UnauthorizedError
from models.campaign import CampaignStatus
from services.municipality import clock as clock_module
from services.municipality.campaign_status_manager import CampaignStatusManager
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController

TODAY = datetime.date(2026, 11, 26)
PACKAGES = [
    SimpleNamespace(id=1, name="Solo impianto", description="Senza accumulo"),
    SimpleNamespace(id=2, name="Impianto + batteria", description="Con accumulo"),
]
VALID = {
    "name": " Cicciano Solare ",
    "opening_date": "2026-12-01",
    "closing_date": "2026-12-20",
    "min_enrollments": 50,
    "package_ids": [2, 1],
}


@pytest.fixture
def dao():
    dao = create_autospec(MunicipalityDAOInterface, instance=True)
    dao.get_available_packages.return_value = PACKAGES
    dao.save_campaign.return_value = SimpleNamespace(id=9, status=CampaignStatus.SCHEDULED)
    return dao


@pytest.fixture
def region():
    region = create_autospec(RegionController, instance=True)
    region.get_authenticated_municipality.return_value = SimpleNamespace(id=3)
    return region


@pytest.fixture
def controller(dao, region):
    return MunicipalityController(dao, region, clock=lambda: TODAY)


def test_get_available_packages_returns_id_name_and_description(controller):
    assert controller.get_available_packages() == [
        {"id": 1, "name": "Solo impianto", "description": "Senza accumulo"},
        {"id": 2, "name": "Impianto + batteria", "description": "Con accumulo"},
    ]


def test_create_campaign_saves_clean_data_for_the_token_municipality(controller, dao, region):
    result = controller.create_campaign(VALID, 3)

    assert result == {
        "campaign_id": 9,
        "status": "SCHEDULED",
        "message": "Campagna creata con successo",
    }
    region.get_authenticated_municipality.assert_called_once_with(3)
    dao.save_campaign.assert_called_once_with(
        {
            "name": "Cicciano Solare",
            "opening_date": datetime.date(2026, 12, 1),
            "closing_date": datetime.date(2026, 12, 20),
            "min_enrollments": 50,
            "package_ids": [2, 1],
        },
        CampaignStatus.SCHEDULED,
        region.get_authenticated_municipality.return_value,
    )


def test_create_campaign_for_a_deleted_municipality_is_unauthorized(controller, dao, region):
    region.get_authenticated_municipality.return_value = None

    with pytest.raises(UnauthorizedError):
        controller.create_campaign(VALID, 3)
    dao.save_campaign.assert_not_called()


def test_invalid_data_never_reaches_the_dao(controller, dao):
    with pytest.raises(InvalidDataError):
        controller.create_campaign(VALID | {"name": ""}, 3)
    dao.save_campaign.assert_not_called()


def test_determine_initial_status(controller):
    service = controller.creation_service

    assert service.determine_initial_status(TODAY) is CampaignStatus.OPEN
    # Midnight passed after the validator read the clock: the campaign has opened.
    assert service.determine_initial_status(datetime.date(2026, 11, 25)) is CampaignStatus.OPEN
    assert service.determine_initial_status(datetime.date(2026, 11, 27)) is (
        CampaignStatus.SCHEDULED
    )


def test_list_campaigns_updates_the_statuses_first(controller, dao):
    calls = []
    dao.update_campaign_statuses.side_effect = lambda today: calls.append(("update", today))
    campaign = SimpleNamespace(
        id=4,
        name="Cicciano Solare",
        opening_date=datetime.date(2026, 11, 1),
        closing_date=datetime.date(2027, 1, 31),
        min_enrollments=50,
        status=CampaignStatus.OPEN,
        packages=[PACKAGES[1], PACKAGES[0]],
    )

    def list_campaigns(municipality_id):
        calls.append(("list", municipality_id))
        return [campaign]

    dao.list_campaigns.side_effect = list_campaigns

    result = controller.list_campaigns(3)

    assert calls == [("update", TODAY), ("list", 3)]
    assert result == [
        {
            "id": 4,
            "name": "Cicciano Solare",
            "opening_date": "2026-11-01",
            "closing_date": "2027-01-31",
            "min_enrollments": 50,
            "status": "OPEN",
            "packages": ["Solo impianto", "Impianto + batteria"],
        }
    ]


def test_list_campaigns_still_lists_when_the_status_update_fails(controller, dao, caplog):
    dao.update_campaign_statuses.side_effect = DataPersistenceError()
    dao.list_campaigns.return_value = []

    assert controller.list_campaigns(3) == []
    dao.list_campaigns.assert_called_once_with(3)
    assert "Campaign statuses not updated" in caplog.text


def test_status_manager_passes_the_date_of_today(dao):
    dao.update_campaign_statuses.return_value = 2

    assert CampaignStatusManager(dao, clock=lambda: TODAY).update_statuses() == 2
    dao.update_campaign_statuses.assert_called_once_with(TODAY)


def test_today_in_rome_uses_the_rome_time_zone(mocker):
    # 23:30 UTC on 31/12 is already 00:30 of 01/01 in Rome.
    utc = datetime.datetime(2026, 12, 31, 23, 30, tzinfo=datetime.UTC)
    fake = mocker.patch.object(clock_module, "datetime", wraps=datetime)
    fake.datetime.now.side_effect = lambda zone: utc.astimezone(zone)

    assert clock_module.today_in_rome() == datetime.date(2027, 1, 1)

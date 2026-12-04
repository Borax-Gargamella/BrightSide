"""Issue #40: `MunicipalityController.list_enrollments` (RF_GCO_4).

The ownership checks use an autospec DAO and `CitizenController`; the lists use the seed
data (SQLite): "Cicciano Solare" has ten enrollments with an energy sheet, Giulia's the latest
(nine added by issue #46), "Ottaviano Solare 2027" 26 without, "Battipaglia Sole" none.
"""

from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.municipality_dao_interface import MunicipalityDAOInterface
from errors import ForbiddenError
from models import Campaign, Enrollment
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_OWNED_MESSAGE,
    MunicipalityController,
)
from services.region.region_controller import RegionController


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def citizen():
    return create_autospec(CitizenController, instance=True)


@pytest.fixture
def dao():
    return create_autospec(MunicipalityDAOInterface, instance=True)


@pytest.fixture
def mocked(dao, citizen):
    region = create_autospec(RegionController, instance=True)
    return MunicipalityController(dao, region, citizen_controller=citizen)


def _campaign(database, name):
    return database.session.query(Campaign).filter_by(name=name).one()


def _list(database, name):
    campaign = _campaign(database, name)
    return MunicipalityController.default().list_enrollments(campaign.municipality_id, campaign.id)


def _expected_order(database, name):
    """Return `(date, package, address)` of every enrollment of the campaign, read from the
    database and sorted as the DAO query sorts them: `enrollment_date`, then id, both
    descending ("latest first")."""
    campaign_id = database.session.query(Campaign).filter_by(name=name).one().id
    rows = database.session.query(Enrollment).filter_by(campaign_id=campaign_id).all()
    rows.sort(key=lambda row: (row.enrollment_date, row.id), reverse=True)
    return [
        (row.enrollment_date.isoformat(), row.package.name, row.energy_sheet.property.address)
        for row in rows
    ]


def test_rf_gco_4_list_enrollments_of_own_campaign(seeded):
    result = _list(seeded, "Cicciano Solare")

    assert len(result) == 10
    assert result[0] == {
        "enrollment_date": "2026-11-21",
        "status": "ACTIVE",
        "package": "Impianto + batteria",
        "address": "Via Roma 10, 80033 Cicciano (NA)",
        "isee_band": "LOWER_MIDDLE",
    }
    assert {item["status"] for item in result} == {"ACTIVE"}
    assert [
        (item["enrollment_date"], item["package"], item["address"]) for item in result
    ] == _expected_order(seeded, "Cicciano Solare")


def test_rf_gco_4_enrollment_without_energy_sheet_has_empty_address(seeded):
    result = _list(seeded, "Ottaviano Solare 2027")

    assert len(result) == 26
    assert {item["address"] for item in result} == {""}
    assert {item["isee_band"] for item in result} == {None}


def test_rf_gco_4_empty_campaign_gives_empty_list(seeded):
    assert _list(seeded, "Battipaglia Sole") == []


def test_rf_gco_4_list_enrollments_returns_the_citizen_controller_list(mocked, dao, citizen):
    dao.get_campaign.return_value = SimpleNamespace(id=7, municipality_id=3)
    citizen.list_campaign_enrollments.return_value = [{"status": "ACTIVE"}]

    assert mocked.list_enrollments(3, 7) == [{"status": "ACTIVE"}]
    dao.get_campaign.assert_called_once_with(7)
    citizen.list_campaign_enrollments.assert_called_once_with(7)


def test_rf_gco_4_campaign_of_another_municipality_is_forbidden(mocked, dao, citizen):
    dao.get_campaign.return_value = SimpleNamespace(id=7, municipality_id=4)

    with pytest.raises(ForbiddenError) as raised:
        mocked.list_enrollments(3, 7)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    citizen.list_campaign_enrollments.assert_not_called()


def test_rf_gco_4_unknown_campaign_is_forbidden(mocked, dao, citizen):
    dao.get_campaign.return_value = None

    with pytest.raises(ForbiddenError) as raised:
        mocked.list_enrollments(3, 999)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    citizen.list_campaign_enrollments.assert_not_called()


def test_rf_gco_4_default_controller_wires_citizen_controller(seeded):
    controller = MunicipalityController.default()
    assert controller.citizen_controller is None

    citizen = controller._citizen()

    assert isinstance(citizen, CitizenController)
    assert citizen.municipality_controller is controller
    assert controller._citizen() is citizen

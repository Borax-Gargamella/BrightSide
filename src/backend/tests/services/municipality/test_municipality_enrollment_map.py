"""Issue #43: `MunicipalityController.get_enrollment_map` (RF_GCO_4).

The ownership checks and the coordinates use an autospec DAO and `CitizenController`; the
other cases use the seed data (SQLite): "Cicciano Solare" has ten enrollments with an energy
sheet and coordinates, Giulia's the latest; "Ottaviano Solare 2027" 26 without an energy
sheet; "Battipaglia Sole" none.
"""

from types import SimpleNamespace
from unittest.mock import create_autospec, patch

import pytest

from dao.municipality_dao_interface import MunicipalityDAOInterface
from errors import ForbiddenError
from external.map_service_client import MapServiceClient
from models import Campaign
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_OWNED_MESSAGE,
    MunicipalityController,
)
from services.region.region_controller import RegionController

POINT_KEYS = {"latitude", "longitude", "package", "status"}


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def citizen():
    return create_autospec(CitizenController, instance=True)


@pytest.fixture
def dao():
    dao = create_autospec(MunicipalityDAOInterface, instance=True)
    dao.get_campaign.return_value = SimpleNamespace(id=7, municipality_id=3)
    return dao


@pytest.fixture
def mocked(dao, citizen):
    region = create_autospec(RegionController, instance=True)
    return MunicipalityController(dao, region, citizen_controller=citizen)


def _map(database, name):
    campaign = database.session.query(Campaign).filter_by(name=name).one()
    return MunicipalityController.default().get_enrollment_map(
        campaign.municipality_id, campaign.id
    )


def _detail(latitude, longitude, package="Solo impianto", status="ACTIVE"):
    """Return an item as `CitizenController.list_campaign_enrollment_details` gives it."""
    return {
        "id": 1,
        "enrollment_date": "2026-11-21",
        "status": status,
        "package_id": 1,
        "package": package,
        "address": "Via Roma 1, 80033 Cicciano (NA)",
        "lot_id": None,
        "latitude": latitude,
        "longitude": longitude,
        "system_size": 3.0,
    }


def test_rf_gco_4_map_returns_points_of_own_campaign(seeded):
    result = _map(seeded, "Cicciano Solare")

    assert result["without_location"] == 0
    assert len(result["points"]) == 10
    assert result["points"][0] == {
        "latitude": 40.9622,
        "longitude": 14.5378,
        "package": "Impianto + batteria",
        "status": "ACTIVE",
    }
    for point in result["points"]:
        assert isinstance(point["latitude"], float)
        assert isinstance(point["longitude"], float)
        assert point["status"] == "ACTIVE"


def test_rf_gco_4_map_skips_property_without_coordinates(mocked, citizen):
    citizen.list_campaign_enrollment_details.return_value = [
        _detail(40.96, 14.53),
        _detail(None, 14.53),
        _detail(40.96, None),
        _detail(None, None),
    ]

    result = mocked.get_enrollment_map(3, 7)

    assert result == {
        "points": [
            {"latitude": 40.96, "longitude": 14.53, "package": "Solo impianto", "status": "ACTIVE"}
        ],
        "without_location": 3,
    }
    citizen.list_campaign_enrollment_details.assert_called_once_with(7)


def test_rf_gco_4_map_counts_enrollments_without_energy_sheet(seeded):
    assert _map(seeded, "Ottaviano Solare 2027") == {"points": [], "without_location": 26}


def test_rf_gco_4_map_of_empty_campaign(seeded):
    assert _map(seeded, "Battipaglia Sole") == {"points": [], "without_location": 0}


def test_rf_gco_4_map_point_has_only_position_package_status(seeded):
    result = _map(seeded, "Cicciano Solare")

    assert set(result) == {"points", "without_location"}
    assert [set(point) for point in result["points"]] == [POINT_KEYS] * 10


def test_rf_gco_4_map_includes_withdrawn_enrollments(mocked, citizen):
    citizen.list_campaign_enrollment_details.return_value = [
        _detail(40.96, 14.53, status="ACTIVE"),
        _detail(40.95, 14.54, package="Impianto + batteria", status="WITHDRAWN"),
    ]

    result = mocked.get_enrollment_map(3, 7)

    assert result["without_location"] == 0
    assert result["points"][1] == {
        "latitude": 40.95,
        "longitude": 14.54,
        "package": "Impianto + batteria",
        "status": "WITHDRAWN",
    }


def test_rf_gco_4_map_campaign_of_another_municipality_is_forbidden(mocked, dao, citizen):
    dao.get_campaign.return_value = SimpleNamespace(id=7, municipality_id=4)

    with pytest.raises(ForbiddenError) as raised:
        mocked.get_enrollment_map(3, 7)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    citizen.list_campaign_enrollment_details.assert_not_called()


def test_rf_gco_4_map_unknown_campaign_is_forbidden(mocked, dao, citizen):
    dao.get_campaign.return_value = None

    with pytest.raises(ForbiddenError) as raised:
        mocked.get_enrollment_map(3, 999)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    citizen.list_campaign_enrollment_details.assert_not_called()


def test_rf_gco_4_map_does_not_call_map_service(seeded):
    with patch.object(
        MapServiceClient, "geocode", side_effect=AssertionError("geocode called")
    ) as geocode:
        result = _map(seeded, "Cicciano Solare")

    assert len(result["points"]) == 10
    geocode.assert_not_called()

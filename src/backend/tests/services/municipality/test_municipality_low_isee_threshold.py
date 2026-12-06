"""Issue #42: low-ISEE share and minimum threshold of `enrollment_statistics` (RF_GCO_4).

The shares use an autospec DAO and `CitizenController`; the thresholds use the seed data
(SQLite): "Ottaviano Solare 2027" has 26 active enrollments, of citizens without an ISEE band,
and asks for at least 30; "Battipaglia Sole" asks for 25 and has no enrollments.
"""

from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.municipality_dao_interface import MunicipalityDAOInterface
from models import Campaign, Citizen, Enrollment
from models.citizen import IseeBand
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController

SOLO = "Solo impianto"
OTTAVIANO = "Ottaviano Solare 2027"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def citizen():
    return create_autospec(CitizenController, instance=True)


@pytest.fixture
def mocked(citizen):
    dao = create_autospec(MunicipalityDAOInterface, instance=True)
    dao.get_campaign.return_value = SimpleNamespace(
        id=7, municipality_id=3, packages=[SimpleNamespace(id=1, name=SOLO)], min_enrollments=4
    )
    region = create_autospec(RegionController, instance=True)
    return MunicipalityController(dao, region, citizen_controller=citizen)


def _statistics(database, name):
    campaign = database.session.query(Campaign).filter_by(name=name).one()
    return MunicipalityController.default().enrollment_statistics(
        campaign.municipality_id, campaign.id
    )


def _set_min_enrollments(database, name, value):
    campaign = database.session.query(Campaign).filter_by(name=name).one()
    campaign.min_enrollments = value
    database.session.commit()


def _enrollment(isee_band=None, status="ACTIVE"):
    """Return an item as `CitizenController.list_campaign_enrollments` gives it."""
    return {
        "enrollment_date": "2026-11-21",
        "status": status,
        "package": SOLO,
        "address": "",
        "isee_band": isee_band,
    }


def test_rf_gco_4_statistics_no_enrollments_share_and_threshold(seeded):
    result = _statistics(seeded, "Battipaglia Sole")

    assert result["low_isee_share"] == 0.0
    assert isinstance(result["low_isee_share"], float)
    assert result["active_enrollments"] == 0
    assert result["min_enrollments"] == 25
    assert result["threshold_reached"] is False


def test_rf_gco_4_statistics_all_low_isee(seeded):
    citizens = (
        seeded.session.query(Citizen)
        .join(Enrollment, Enrollment.citizen_id == Citizen.id)
        .join(Enrollment.campaign)
        .filter(Campaign.name == OTTAVIANO)
        .all()
    )
    for item in citizens:
        item.isee_band = IseeBand.LOW
    seeded.session.commit()

    result = _statistics(seeded, OTTAVIANO)

    assert result["low_isee_share"] == 1.0
    assert result["active_enrollments"] == 26


def test_rf_gco_4_statistics_threshold_reached_exactly(seeded):
    _set_min_enrollments(seeded, OTTAVIANO, 26)

    result = _statistics(seeded, OTTAVIANO)

    assert result["active_enrollments"] == 26
    assert result["min_enrollments"] == 26
    assert result["threshold_reached"] is True


def test_rf_gco_4_statistics_threshold_one_short(seeded):
    _set_min_enrollments(seeded, OTTAVIANO, 27)

    result = _statistics(seeded, OTTAVIANO)

    assert result["active_enrollments"] == 26
    assert result["min_enrollments"] == 27
    assert result["threshold_reached"] is False


def test_rf_gco_4_statistics_without_isee_band_counted_as_not_low(mocked, citizen):
    citizen.list_campaign_enrollments.return_value = [
        _enrollment("LOW"),
        _enrollment(None),
        _enrollment(None),
        _enrollment("LOWER_MIDDLE"),
    ]

    result = mocked.enrollment_statistics(3, 7)

    assert result["low_isee_share"] == 0.25
    assert result["active_enrollments"] == 4
    assert result["min_enrollments"] == 4
    assert result["threshold_reached"] is True


def test_rf_gco_4_statistics_withdrawn_excluded_from_share(mocked, citizen):
    citizen.list_campaign_enrollments.return_value = [
        _enrollment("LOW"),
        _enrollment(None),
        _enrollment("LOW", "WITHDRAWN"),
        _enrollment("LOW", "WITHDRAWN"),
    ]

    result = mocked.enrollment_statistics(3, 7)

    assert result["low_isee_share"] == 0.5
    assert result["active_enrollments"] == 2
    assert result["threshold_reached"] is False


def test_rf_gco_4_statistics_only_withdrawn_share_is_zero(mocked, citizen):
    citizen.list_campaign_enrollments.return_value = [
        _enrollment("LOW", "WITHDRAWN"),
        _enrollment("LOW", "WITHDRAWN"),
    ]

    result = mocked.enrollment_statistics(3, 7)

    assert result["low_isee_share"] == 0.0
    assert isinstance(result["low_isee_share"], float)
    assert result["active_enrollments"] == 0
    assert result["threshold_reached"] is False


@pytest.mark.parametrize(
    ("low", "active", "expected"),
    [(11, 42, 0.26), (1, 3, 0.33)],
)
def test_rf_gco_4_statistics_share_rounded_to_two_decimals(mocked, citizen, low, active, expected):
    citizen.list_campaign_enrollments.return_value = [_enrollment("LOW")] * low + [
        _enrollment("HIGH")
    ] * (active - low)

    result = mocked.enrollment_statistics(3, 7)

    assert result["low_isee_share"] == expected


def test_rf_gco_4_statistics_active_enrollments_equal_active_count(mocked, citizen):
    citizen.list_campaign_enrollments.return_value = [
        _enrollment("LOW"),
        _enrollment(None),
        _enrollment("HIGH"),
        _enrollment(None, "WITHDRAWN"),
    ]

    result = mocked.enrollment_statistics(3, 7)

    assert result["active_enrollments"] == result["by_status"]["ACTIVE"] == 3

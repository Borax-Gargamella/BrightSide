"""Issue #41: `MunicipalityController.enrollment_statistics` (RF_GCO_4).

The ownership checks and the package names use an autospec DAO and `CitizenController`; the
other cases use the seed data (SQLite): "Ottaviano Solare 2027" has 26 active enrollments,
17 with "Solo impianto" and 9 with "Impianto + batteria"; "Battipaglia Sole" admits only
"Solo impianto" and has no enrollments.
"""

import datetime
from types import SimpleNamespace
from unittest.mock import create_autospec, patch

import pytest

from dao.municipality_dao_interface import MunicipalityDAOInterface
from errors import ForbiddenError
from models import Campaign, Citizen, Enrollment, Package
from models.enrollment import EnrollmentStatus
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_OWNED_MESSAGE,
    MunicipalityController,
)
from services.region.region_controller import RegionController

SOLO = "Solo impianto"
BATTERY = "Impianto + batteria"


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
    dao.get_campaign.return_value = SimpleNamespace(
        id=7,
        municipality_id=3,
        packages=[SimpleNamespace(id=2, name=BATTERY), SimpleNamespace(id=1, name=SOLO)],
        min_enrollments=50,
    )
    return dao


@pytest.fixture
def mocked(dao, citizen):
    region = create_autospec(RegionController, instance=True)
    return MunicipalityController(dao, region, citizen_controller=citizen)


def _statistics(database, name):
    campaign = database.session.query(Campaign).filter_by(name=name).one()
    return MunicipalityController.default().enrollment_statistics(
        campaign.municipality_id, campaign.id
    )


def _enrollment(package=SOLO, status="ACTIVE"):
    """Return an item as `CitizenController.list_campaign_enrollments` gives it."""
    return {
        "enrollment_date": "2026-11-21",
        "status": status,
        "package": package,
        "address": "",
        "isee_band": None,
    }


def _withdraw_one(database, campaign_name, package_name):
    """Withdraw one active enrollment of the campaign with the package."""
    enrollment = (
        database.session.query(Enrollment)
        .join(Enrollment.campaign)
        .join(Enrollment.package)
        .filter(Campaign.name == campaign_name, Package.name == package_name)
        .filter(Enrollment.status == EnrollmentStatus.ACTIVE)
        .first()
    )
    enrollment.status = EnrollmentStatus.WITHDRAWN
    database.session.commit()


def test_rf_gco_4_statistics_no_enrollments(seeded):
    assert _statistics(seeded, "Battipaglia Sole") == {
        "by_status": {"ACTIVE": 0, "WITHDRAWN": 0},
        "by_package": {SOLO: 0},
        "low_isee_share": 0.0,
        "active_enrollments": 0,
        "min_enrollments": 25,
        "threshold_reached": False,
    }


def test_rf_gco_4_statistics_one_enrollment(seeded):
    campaign = seeded.session.query(Campaign).filter_by(name="Battipaglia Sole").one()
    seeded.session.add(
        Enrollment(
            enrollment_date=datetime.date(2026, 11, 22),
            status=EnrollmentStatus.ACTIVE,
            citizen=seeded.session.query(Citizen).filter_by(email="giulia@example.com").one(),
            campaign=campaign,
            package=seeded.session.query(Package).filter_by(name=SOLO).one(),
        )
    )
    seeded.session.commit()

    assert _statistics(seeded, "Battipaglia Sole") == {
        "by_status": {"ACTIVE": 1, "WITHDRAWN": 0},
        "by_package": {SOLO: 1},
        "low_isee_share": 0.0,
        "active_enrollments": 1,
        "min_enrollments": 25,
        "threshold_reached": False,
    }


def test_rf_gco_4_statistics_several_statuses_and_packages(seeded):
    _withdraw_one(seeded, "Ottaviano Solare 2027", SOLO)
    _withdraw_one(seeded, "Ottaviano Solare 2027", BATTERY)

    result = _statistics(seeded, "Ottaviano Solare 2027")

    assert result == {
        "by_status": {"ACTIVE": 24, "WITHDRAWN": 2},
        "by_package": {SOLO: 16, BATTERY: 8},
        "low_isee_share": 0.0,
        "active_enrollments": 24,
        "min_enrollments": 30,
        "threshold_reached": False,
    }
    assert list(result["by_status"]) == ["ACTIVE", "WITHDRAWN"]
    assert list(result["by_package"]) == [SOLO, BATTERY]


def test_rf_gco_4_statistics_withdrawn_not_in_package_counts(mocked, citizen):
    citizen.list_campaign_enrollments.return_value = [
        _enrollment(SOLO, "ACTIVE"),
        _enrollment(SOLO, "WITHDRAWN"),
        _enrollment(BATTERY, "WITHDRAWN"),
        _enrollment("Pacchetto ritirato", "WITHDRAWN"),
        _enrollment("Pacchetto non ammesso", "ACTIVE"),
    ]

    result = mocked.enrollment_statistics(3, 7)

    assert result == {
        "by_status": {"ACTIVE": 2, "WITHDRAWN": 3},
        "by_package": {SOLO: 1, BATTERY: 0, "Pacchetto non ammesso": 1},
        "low_isee_share": 0.0,
        "active_enrollments": 2,
        "min_enrollments": 50,
        "threshold_reached": False,
    }
    assert list(result["by_package"]) == [SOLO, BATTERY, "Pacchetto non ammesso"]
    citizen.list_campaign_enrollments.assert_called_once_with(7)


def test_rf_gco_4_statistics_lists_admitted_packages_without_enrollments(mocked, citizen):
    citizen.list_campaign_enrollments.return_value = [_enrollment(BATTERY)]

    result = mocked.enrollment_statistics(3, 7)

    assert result == {
        "by_status": {"ACTIVE": 1, "WITHDRAWN": 0},
        "by_package": {SOLO: 0, BATTERY: 1},
        "low_isee_share": 0.0,
        "active_enrollments": 1,
        "min_enrollments": 50,
        "threshold_reached": False,
    }
    assert list(result["by_package"]) == [SOLO, BATTERY]


def test_rf_gco_4_statistics_campaign_of_another_municipality_is_forbidden(mocked, dao, citizen):
    dao.get_campaign.return_value = SimpleNamespace(id=7, municipality_id=4, packages=[])

    with pytest.raises(ForbiddenError) as raised:
        mocked.enrollment_statistics(3, 7)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    citizen.list_campaign_enrollments.assert_not_called()


def test_rf_gco_4_statistics_unknown_campaign_is_forbidden(mocked, dao, citizen):
    dao.get_campaign.return_value = None

    with pytest.raises(ForbiddenError) as raised:
        mocked.enrollment_statistics(3, 999)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    citizen.list_campaign_enrollments.assert_not_called()


def test_rf_gco_4_statistics_does_not_update_campaign_statuses(seeded):
    with patch.object(
        MunicipalityController, "update_status", side_effect=AssertionError("statuses updated")
    ) as update_status:
        result = _statistics(seeded, "Ottaviano Solare 2027")

    assert result["by_status"] == {"ACTIVE": 26, "WITHDRAWN": 0}
    update_status.assert_not_called()

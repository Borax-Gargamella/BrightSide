"""Test frames of UC_GCO_1 (docs/spec/test/cp_UC_GCO_1.md, test plan C10_TP 9.4).

`CampaignCreationService.create_campaign` runs on the real DAOs and the seed data (SQLite),
with the system date fixed at 26/11/2026 as in the test plan. The user is the Comune di
Cicciano; N is the number of campaigns before the test.
"""

import datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from dao.municipality_dao import MunicipalityDAO
from dao.region_dao import RegionDAO
from errors import DataPersistenceError, InconsistentDatesError, InvalidDataError
from models import Campaign, CampaignStatus, Municipality, Package
from models.associations import campaign_package
from seed import seed_database
from services.municipality.campaign_creation_service import (
    SAVE_ERROR_MESSAGE,
    CampaignCreationService,
)
from services.municipality.campaign_validator import (
    CLOSING_BEFORE_OPENING_MESSAGE,
    CLOSING_DATE_MESSAGE,
    MIN_ENROLLMENTS_MISSING_MESSAGE,
    MIN_ENROLLMENTS_NOT_POSITIVE_MESSAGE,
    NAME_MISSING_MESSAGE,
    NAME_TOO_LONG_MESSAGE,
    OPENING_BEFORE_TODAY_MESSAGE,
    OPENING_DATE_MESSAGE,
    PACKAGE_INVALID_MESSAGE,
    PACKAGES_MISSING_MESSAGE,
)
from services.region.region_controller import RegionController

TODAY = datetime.date(2026, 11, 26)
DATES = ["opening_date", "closing_date"]


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def service(seeded):
    return CampaignCreationService(
        MunicipalityDAO(), RegionController(RegionDAO()), clock=lambda: TODAY
    )


@pytest.fixture
def cicciano(seeded):
    return Municipality.query.filter_by(name="Cicciano").one()


def ids(*names):
    """Ids of the packages with these names; an unknown name gets an id that does not exist."""
    known = {package.name: package.id for package in Package.query.all()}
    missing = max(known.values()) + 100
    return [known.get(name, missing) for name in names]


def data(**changes):
    """The valid input of the test frames, with the given changes."""
    campaign_data = {
        "name": "Cicciano Solare",
        "opening_date": "2026-12-01",
        "closing_date": "2026-12-20",
        "min_enrollments": 50,
        "package_ids": ids("Solo impianto"),
    }
    return campaign_data | changes


def campaigns(database):
    return database.session.scalar(select(func.count()).select_from(Campaign))


def links(database):
    return database.session.scalar(select(func.count()).select_from(campaign_package))


def refused(seeded, service, cicciano, error, campaign_data):
    """Run the frame, expect `error`, check that nothing was saved, return the error."""
    before = campaigns(seeded), links(seeded)
    with pytest.raises(error) as raised:
        service.create_campaign(campaign_data, cicciano.id)
    assert (campaigns(seeded), links(seeded)) == before
    return raised.value


def test_tc_gco_1_1_empty_name(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(name=""))

    assert error.status == 400
    assert error.fields == ["name"]
    assert error.message == NAME_MISSING_MESSAGE


def test_tc_gco_1_1_name_of_only_spaces(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(name="   "))

    assert error.fields == ["name"]


def test_tc_gco_1_2_missing_opening_date(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(opening_date=None))

    assert error.status == 400
    assert error.fields == ["opening_date"]
    assert error.message == OPENING_DATE_MESSAGE


def test_tc_gco_1_3_opening_date_in_the_past(seeded, service, cicciano):
    error = refused(
        seeded, service, cicciano, InconsistentDatesError, data(opening_date="2026-11-20")
    )

    assert error.status == 400
    assert error.code == "INCONSISTENT_DATES"
    assert error.fields == DATES
    assert error.message == OPENING_BEFORE_TODAY_MESSAGE


def test_tc_gco_1_4_missing_closing_date(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(closing_date=None))

    assert error.status == 400
    assert error.fields == ["closing_date"]
    assert error.message == CLOSING_DATE_MESSAGE


def test_tc_gco_1_5_closing_date_before_opening_date(seeded, service, cicciano):
    error = refused(
        seeded,
        service,
        cicciano,
        InconsistentDatesError,
        data(opening_date="2026-12-15", closing_date="2026-12-10"),
    )

    assert error.status == 400
    assert error.fields == DATES
    assert error.message == CLOSING_BEFORE_OPENING_MESSAGE


def test_tc_gco_1_6_empty_min_enrollments(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(min_enrollments=""))

    assert error.status == 400
    assert error.fields == ["min_enrollments"]
    assert error.message == MIN_ENROLLMENTS_MISSING_MESSAGE


def test_tc_gco_1_7_min_enrollments_zero(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(min_enrollments=0))

    assert error.status == 400
    assert error.fields == ["min_enrollments"]
    assert error.message == MIN_ENROLLMENTS_NOT_POSITIVE_MESSAGE


def test_tc_gco_1_8_no_package(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(package_ids=[]))

    assert error.status == 400
    assert error.fields == ["package_ids"]
    assert error.message == PACKAGES_MISSING_MESSAGE


def test_tc_gco_1_9_package_not_available(seeded, service, cicciano):
    error = refused(
        seeded, service, cicciano, InvalidDataError, data(package_ids=ids("Solo batteria"))
    )

    assert error.status == 400
    assert error.fields == ["package_ids"]
    assert error.message == PACKAGE_INVALID_MESSAGE


def test_tc_gco_1_10_save_fails_and_rolls_back(seeded, service, cicciano, mocker):
    mocker.patch.object(
        seeded.session,
        "commit",
        side_effect=OperationalError("COMMIT", {}, Exception("connection lost")),
    )
    campaign_data = data(package_ids=ids("Solo impianto", "Impianto + batteria"))

    error = refused(seeded, service, cicciano, DataPersistenceError, campaign_data)

    assert error.status == 500
    assert error.code == "DATA_PERSISTENCE_ERROR"
    assert error.message == SAVE_ERROR_MESSAGE
    assert SAVE_ERROR_MESSAGE == (
        "Impossibile salvare la campagna a causa di un errore di sistema. Riprovare più tardi"
    )


def test_tc_gco_1_11_opening_today_is_saved_open(seeded, service, cicciano):
    before = campaigns(seeded)
    both = ids("Solo impianto", "Impianto + batteria")

    campaign = service.create_campaign(
        data(opening_date="2026-11-26", package_ids=both), cicciano.id
    )

    seeded.session.expire_all()
    saved = seeded.session.get(Campaign, campaign.id)
    assert campaigns(seeded) == before + 1
    assert saved.status is CampaignStatus.OPEN
    assert saved.name == "Cicciano Solare"
    assert saved.opening_date == TODAY
    assert saved.closing_date == datetime.date(2026, 12, 20)
    assert saved.min_enrollments == 50
    assert saved.municipality_id == cicciano.id
    assert sorted(package.id for package in saved.packages) == sorted(both)


def test_tc_gco_1_12_future_opening_is_saved_scheduled(seeded, service, cicciano):
    before = campaigns(seeded)

    campaign = service.create_campaign(
        data(
            name="Cicciano Solare 2027",
            opening_date="2027-01-10",
            closing_date="2027-02-28",
            min_enrollments=40,
        ),
        cicciano.id,
    )

    seeded.session.expire_all()
    saved = seeded.session.get(Campaign, campaign.id)
    assert campaigns(seeded) == before + 1
    assert saved.status is CampaignStatus.SCHEDULED
    assert saved.name == "Cicciano Solare 2027"
    assert saved.min_enrollments == 40
    assert [package.name for package in saved.packages] == ["Solo impianto"]


def test_tc_gco_1_13_name_of_256_characters(seeded, service, cicciano):
    error = refused(seeded, service, cicciano, InvalidDataError, data(name="A" * 256))

    assert error.status == 400
    assert error.fields == ["name"]
    assert error.message == NAME_TOO_LONG_MESSAGE

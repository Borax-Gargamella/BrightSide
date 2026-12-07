"""Issue #75: campaign editing of `MunicipalityController` by status (RF_GCO_2, SCD_GCO_1).

The flows use the seed data (SQLite): "Nola Energia 2027" of Nola is scheduled (1 March to
31 March 2027, both packages), "Cicciano Solare" of Cicciano is open (1 November 2026 to
31 January 2027, both packages). Today is fixed at 2 December 2026.
"""

import datetime

import pytest
from sqlalchemy import update

from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import CAMPAIGN_NOT_EDITABLE_MESSAGE
from errors import (
    ConflictError,
    DataPersistenceError,
    ForbiddenError,
    InconsistentDatesError,
    InvalidDataError,
)
from models import Campaign, CampaignStatus, Municipality, Package
from seed import seed_database
from services.municipality.campaign_creation_service import SAVE_ERROR_MESSAGE
from services.municipality.campaign_validator import (
    CLOSING_BEFORE_OPENING_MESSAGE,
    CLOSING_DATE_MESSAGE,
    FIELDS_MESSAGE,
    OPENING_BEFORE_TODAY_MESSAGE,
    PACKAGE_INVALID_MESSAGE,
)
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_OWNED_MESSAGE,
    CLOSING_BEFORE_TODAY_MESSAGE,
    UPDATED_MESSAGE,
    MunicipalityController,
)
from services.region.region_controller import RegionController

TODAY = datetime.date(2026, 12, 2)


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def controller(seeded):
    return MunicipalityController(
        MunicipalityDAO(), RegionController.default(), clock=lambda: TODAY
    )


def _municipality_id(database, name):
    return database.session.query(Municipality).filter_by(name=name).one().id


def _campaign(database, name):
    database.session.expire_all()
    return database.session.query(Campaign).filter_by(name=name).one()


def _package_id(database, name):
    return database.session.query(Package).filter_by(name=name).one().id


def _set(database, name, **values):
    """Change a campaign in the database, as another request or an earlier day would."""
    database.session.execute(
        update(Campaign)
        .where(Campaign.name == name)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    database.session.commit()


def _nola(database, controller, **changes):
    """Edit "Nola Energia 2027" as Nola with valid data and the given changes."""
    data = {
        "name": " Nola Sole 2027 ",
        "opening_date": "2027-04-01",
        "closing_date": "2027-05-31",
        "min_enrollments": 70,
        "package_ids": [_package_id(database, "Impianto + batteria")],
    } | changes
    campaign = _campaign(database, "Nola Energia 2027")
    return controller.update_campaign(_municipality_id(database, "Nola"), campaign.id, data)


def _cicciano(database, controller, data):
    """Edit "Cicciano Solare" as Cicciano."""
    campaign = _campaign(database, "Cicciano Solare")
    return controller.update_campaign(_municipality_id(database, "Cicciano"), campaign.id, data)


def _snapshot(campaign):
    return (
        campaign.name,
        campaign.opening_date,
        campaign.closing_date,
        campaign.min_enrollments,
        campaign.status,
        sorted(package.name for package in campaign.packages),
    )


# SCHEDULED: every field (update_campaign() of SCD_GCO_1).


def test_rf_gco_2_scheduled_campaign_changes_every_field(seeded, controller):
    result = _nola(seeded, controller)

    campaign = _campaign(seeded, "Nola Sole 2027")
    assert result == {
        "id": campaign.id,
        "name": "Nola Sole 2027",
        "opening_date": "2027-04-01",
        "closing_date": "2027-05-31",
        "min_enrollments": 70,
        "status": "SCHEDULED",
        "packages": ["Impianto + batteria"],
        "message": UPDATED_MESSAGE,
    }
    assert _snapshot(campaign) == (
        "Nola Sole 2027",
        datetime.date(2027, 4, 1),
        datetime.date(2027, 5, 31),
        70,
        CampaignStatus.SCHEDULED,
        ["Impianto + batteria"],
    )


def test_rf_gco_2_scheduled_campaign_opening_today_becomes_open(seeded, controller):
    result = _nola(seeded, controller, opening_date=TODAY.isoformat())

    assert result["status"] == "OPEN"
    assert _campaign(seeded, "Nola Sole 2027").status is CampaignStatus.OPEN


def test_rf_gco_2_scheduled_campaign_invalid_fields_are_reported_together(seeded, controller):
    before = _snapshot(_campaign(seeded, "Nola Energia 2027"))

    with pytest.raises(InvalidDataError) as raised:
        _nola(seeded, controller, name="  ", min_enrollments=0)

    assert raised.value.message == FIELDS_MESSAGE
    assert raised.value.fields == ["name", "min_enrollments"]
    assert _snapshot(_campaign(seeded, "Nola Energia 2027")) == before


def test_rf_gco_2_scheduled_campaign_opening_before_today_is_refused(seeded, controller):
    with pytest.raises(InconsistentDatesError) as raised:
        _nola(seeded, controller, opening_date="2026-12-01")

    assert raised.value.message == OPENING_BEFORE_TODAY_MESSAGE
    assert raised.value.fields == ["opening_date", "closing_date"]


def test_rf_gco_2_scheduled_campaign_closing_before_opening_is_refused(seeded, controller):
    with pytest.raises(InconsistentDatesError) as raised:
        _nola(seeded, controller, closing_date="2027-03-31")

    assert raised.value.message == CLOSING_BEFORE_OPENING_MESSAGE
    assert raised.value.fields == ["opening_date", "closing_date"]


def test_rf_gco_2_scheduled_campaign_unknown_package_is_refused(seeded, controller):
    with pytest.raises(InvalidDataError) as raised:
        _nola(seeded, controller, package_ids=[999999])

    assert raised.value.message == PACKAGE_INVALID_MESSAGE
    assert raised.value.fields == ["package_ids"]
    assert len(_campaign(seeded, "Nola Energia 2027").packages) == 2


# OPEN: only the closing date (update_closing_date() of SCD_GCO_1).


def test_rf_gco_2_open_campaign_changes_only_the_closing_date(seeded, controller):
    before = _snapshot(_campaign(seeded, "Cicciano Solare"))
    data = {
        "name": "Altro nome",
        "opening_date": "2027-01-01",
        "closing_date": "2027-02-28",
        "min_enrollments": 1,
        "package_ids": [_package_id(seeded, "Solo impianto")],
    }

    result = _cicciano(seeded, controller, data)

    after = _snapshot(_campaign(seeded, "Cicciano Solare"))
    assert after == (*before[:2], datetime.date(2027, 2, 28), *before[3:])
    assert result["closing_date"] == "2027-02-28"
    assert result["status"] == "OPEN"
    assert result["packages"] == ["Solo impianto", "Impianto + batteria"]
    assert result["message"] == UPDATED_MESSAGE


def test_rf_gco_2_open_campaign_closing_date_today_is_accepted(seeded, controller):
    result = _cicciano(seeded, controller, {"closing_date": TODAY.isoformat()})

    assert result["closing_date"] == TODAY.isoformat()
    assert _campaign(seeded, "Cicciano Solare").closing_date == TODAY


def test_rf_gco_2_open_campaign_closing_before_today_is_refused(seeded, controller):
    with pytest.raises(InconsistentDatesError) as raised:
        _cicciano(seeded, controller, {"closing_date": "2026-12-01"})

    assert raised.value.message == CLOSING_BEFORE_TODAY_MESSAGE
    assert raised.value.fields == ["closing_date"]
    assert _campaign(seeded, "Cicciano Solare").closing_date == datetime.date(2027, 1, 31)


@pytest.mark.parametrize("closing_date", [None, "", "31/01/2027", 20270131])
def test_rf_gco_2_open_campaign_missing_closing_date_is_refused(seeded, controller, closing_date):
    with pytest.raises(InvalidDataError) as raised:
        _cicciano(seeded, controller, {"closing_date": closing_date})

    assert raised.value.message == CLOSING_DATE_MESSAGE
    assert raised.value.fields == ["closing_date"]


def test_rf_gco_2_open_campaign_closing_before_opening_is_refused(seeded, controller):
    # An open campaign whose opening date is still to come (data saved before the checks).
    _set(seeded, "Cicciano Solare", opening_date=datetime.date(2026, 12, 10))

    with pytest.raises(InconsistentDatesError) as raised:
        _cicciano(seeded, controller, {"closing_date": "2026-12-05"})

    assert raised.value.message == CLOSING_BEFORE_OPENING_MESSAGE
    assert raised.value.fields == ["closing_date"]


# CANCELLED and CLOSED: final states.


@pytest.mark.parametrize("status", [CampaignStatus.CANCELLED, CampaignStatus.CLOSED])
def test_rf_gco_2_cancelled_or_closed_campaign_cannot_be_changed(seeded, controller, status):
    _set(seeded, "Cicciano Solare", status=status)
    before = _snapshot(_campaign(seeded, "Cicciano Solare"))

    with pytest.raises(ConflictError) as raised:
        _cicciano(seeded, controller, {"closing_date": "2027-02-28"})

    assert raised.value.message == CAMPAIGN_NOT_EDITABLE_MESSAGE
    assert _snapshot(_campaign(seeded, "Cicciano Solare")) == before


def test_rf_gco_2_expired_campaign_counts_as_closed(seeded, controller, mocker):
    # The status update failed: the stored status is still OPEN after the closing date.
    mocker.patch.object(
        controller.status_manager, "update_statuses", side_effect=DataPersistenceError()
    )
    _set(seeded, "Cicciano Solare", closing_date=datetime.date(2026, 11, 30))

    with pytest.raises(ConflictError) as raised:
        _cicciano(seeded, controller, {"closing_date": "2027-02-28"})

    assert raised.value.message == CAMPAIGN_NOT_EDITABLE_MESSAGE
    assert _campaign(seeded, "Cicciano Solare").closing_date == datetime.date(2026, 11, 30)


def test_rf_gco_2_started_scheduled_campaign_counts_as_open(seeded, controller, mocker):
    # The status update failed: the stored status is still SCHEDULED after the opening date.
    mocker.patch.object(
        controller.status_manager, "update_statuses", side_effect=DataPersistenceError()
    )
    _set(seeded, "Nola Energia 2027", opening_date=datetime.date(2026, 12, 1))
    campaign = _campaign(seeded, "Nola Energia 2027")

    result = controller.update_campaign(
        _municipality_id(seeded, "Nola"),
        campaign.id,
        {"name": "Altro nome", "closing_date": "2027-04-30"},
    )

    assert (result["name"], result["closing_date"], result["status"]) == (
        "Nola Energia 2027",
        "2027-04-30",
        "OPEN",
    )
    assert _campaign(seeded, "Nola Energia 2027").status is CampaignStatus.OPEN


# Ownership and errors.


def test_rf_gco_2_campaign_of_another_municipality_is_forbidden(seeded, controller):
    campaign = _campaign(seeded, "Cicciano Solare")

    with pytest.raises(ForbiddenError) as raised:
        controller.update_campaign(
            _municipality_id(seeded, "Ottaviano"), campaign.id, {"closing_date": "2027-02-28"}
        )

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    assert _campaign(seeded, "Cicciano Solare").closing_date == datetime.date(2027, 1, 31)


def test_rf_gco_2_unknown_campaign_is_forbidden(seeded, controller):
    with pytest.raises(ForbiddenError) as raised:
        controller.update_campaign(
            _municipality_id(seeded, "Cicciano"), 999999, {"closing_date": "2027-02-28"}
        )

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE


def test_rf_gco_2_database_error_gives_the_save_message(seeded, controller, mocker):
    mocker.patch.object(controller.dao, "update_campaign", side_effect=DataPersistenceError())

    with pytest.raises(DataPersistenceError) as raised:
        _cicciano(seeded, controller, {"closing_date": "2027-02-28"})

    assert raised.value.message == SAVE_ERROR_MESSAGE

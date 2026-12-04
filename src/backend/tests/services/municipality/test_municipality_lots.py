"""Issue #46: lot management of `MunicipalityController` (RF_GCO_6).

The flows use the seed data (SQLite): "Cicciano Solare" of Cicciano, with Giulia's
enrollment, gets the geocoded enrollments each test needs; "Lotto 1" of "Ottaviano Solare
2027" has an offer, "Lotto 2" none, "Lotto 3" is closed. Ownership, wiring and the race
on the save use autospec mocks. Today is fixed at 2 December 2026.
"""

import datetime
from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import (
    ENROLLMENT_IN_ANOTHER_LOT_MESSAGE,
    MunicipalityDAOInterface,
)
from errors import ConflictError, ForbiddenError, InvalidDataError
from models import (
    Campaign,
    CampaignStatus,
    Citizen,
    EnergySheet,
    Enrollment,
    EnrollmentStatus,
    Lot,
    LotStatus,
    Package,
    Property,
)
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.installer.installer_controller import InstallerController
from services.municipality.municipality_controller import (
    CAMPAIGN_CANCELLED_MESSAGE,
    CAMPAIGN_NOT_OWNED_MESSAGE,
    ENROLLMENT_NOT_OF_CAMPAIGN_MESSAGE,
    ENROLLMENT_WITHDRAWN_MESSAGE,
    ENROLLMENTS_MISSING_MESSAGE,
    LOT_CLOSED_MESSAGE,
    LOT_CREATED_MESSAGE,
    LOT_FIELDS_MESSAGE,
    LOT_HAS_OFFERS_MESSAGE,
    LOT_NAME_MISSING_MESSAGE,
    LOT_NAME_TOO_LONG_MESSAGE,
    LOT_NOT_OWNED_MESSAGE,
    LOT_UPDATE_FIELDS_MESSAGE,
    LOT_UPDATED_MESSAGE,
    NO_COORDINATES_MESSAGE,
    OFFERS_CLOSING_DATE_MESSAGE,
    OFFERS_CLOSING_DATE_PAST_MESSAGE,
    MunicipalityController,
)
from services.region.region_controller import RegionController

TODAY = datetime.date(2026, 12, 2)
DEADLINE = "2027-01-20"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def controller(seeded):
    return MunicipalityController(
        MunicipalityDAO(), RegionController.default(), clock=lambda: TODAY
    )


def _campaign(database, name="Cicciano Solare"):
    return database.session.query(Campaign).filter_by(name=name).one()


def _lot(database, name):
    return database.session.query(Lot).filter_by(name=name).one()


def _package(database, name):
    return database.session.query(Package).filter_by(name=name).one()


def _enroll(
    database,
    campaign_name="Cicciano Solare",
    package="Solo impianto",
    system_size=3.0,
    coordinates=(40.96, 14.54),
    status=EnrollmentStatus.ACTIVE,
):
    """Add an enrollment of Giulia with a new property and energy sheet; return its id."""
    giulia = database.session.query(Citizen).filter_by(email="giulia@example.com").one()
    campaign = _campaign(database, campaign_name)
    home = Property(
        address="Via Esempio 1, 80033 Cicciano (NA)",
        latitude=coordinates[0],
        longitude=coordinates[1],
        citizen=giulia,
        municipality=campaign.municipality,
    )
    sheet = EnergySheet(
        generation_date=datetime.date(2026, 11, 22),
        system_size=system_size,
        property=home,
        citizen=giulia,
    )
    enrollment = Enrollment(
        enrollment_date=datetime.date(2026, 11, 23),
        status=status,
        citizen=giulia,
        campaign=campaign,
        package=_package(database, package),
        energy_sheet=sheet,
    )
    database.session.add_all([home, sheet, enrollment])
    database.session.commit()
    return enrollment.id


def _owner(database, campaign_name="Cicciano Solare"):
    return _campaign(database, campaign_name).municipality_id


def _create(controller, database, ids, name="Lotto Centro", deadline=DEADLINE):
    campaign = _campaign(database)
    return controller.create_lot(campaign.municipality_id, campaign.id, name, ids, deadline)


def _lot_ids(database, *enrollment_ids):
    database.session.expire_all()
    return [database.session.get(Enrollment, item).lot_id for item in enrollment_ids]


# Creation (acceptance criterion: creation with computed values).


def test_rf_gco_6_create_lot_computes_values(controller, seeded):
    first = _enroll(seeded, system_size=3.0, coordinates=(40.96, 14.54))
    second = _enroll(seeded, "Cicciano Solare", "Impianto + batteria", 4.25, (40.97, 14.55))
    no_sheet_position = _enroll(seeded, system_size=2.333, coordinates=(None, None))

    result = _create(controller, seeded, [first, second, no_sheet_position])

    lot = _lot(seeded, "Lotto Centro")
    assert result == {
        "id": lot.id,
        "name": "Lotto Centro",
        "member_count": 3,
        "total_power_kwp": 9.58,
        "latitude": 40.965,
        "longitude": 14.545,
        "status": "OPEN",
        "offers_closing_date": DEADLINE,
        "packages": [
            {"id": _package(seeded, "Solo impianto").id, "name": "Solo impianto"},
            {"id": _package(seeded, "Impianto + batteria").id, "name": "Impianto + batteria"},
        ],
        "has_offers": False,
        "enrollment_ids": sorted([first, second, no_sheet_position]),
        "message": LOT_CREATED_MESSAGE,
    }
    assert (lot.member_count, lot.total_power_kwp, lot.status) == (3, 9.58, LotStatus.OPEN)
    assert lot.offers_closing_date == datetime.date(2027, 1, 20)
    assert lot.campaign_id == _campaign(seeded).id
    assert _lot_ids(seeded, first, second, no_sheet_position) == [lot.id] * 3


def test_rf_gco_6_create_lot_rounds_the_coordinates_and_strips_the_name(controller, seeded):
    first = _enroll(seeded, coordinates=(40.1234561, 14.0))
    second = _enroll(seeded, coordinates=(40.1234562, 14.0))

    result = _create(controller, seeded, [first, second, first], name="  Lotto Sud  ")

    assert result["name"] == "Lotto Sud"
    assert result["latitude"] == 40.123456
    assert result["member_count"] == 2


def test_rf_gco_6_create_lot_counts_an_enrollment_without_energy_sheet_as_zero(controller, seeded):
    located = _enroll(seeded, system_size=2.5)
    without_sheet = Enrollment(
        enrollment_date=datetime.date(2026, 11, 24),
        status=EnrollmentStatus.ACTIVE,
        citizen=seeded.session.query(Citizen).filter_by(email="giulia@example.com").one(),
        campaign=_campaign(seeded),
        package=_package(seeded, "Solo impianto"),
    )
    seeded.session.add(without_sheet)
    seeded.session.commit()

    result = _create(controller, seeded, [located, without_sheet.id])

    assert (result["member_count"], result["total_power_kwp"]) == (2, 2.5)


# Enrollment checks.


def test_rf_gco_6_enrollment_already_in_a_lot_is_refused(controller, seeded):
    first, second = _enroll(seeded), _enroll(seeded)
    _create(controller, seeded, [first], name="Lotto Nord")
    lots = seeded.session.query(Lot).count()

    with pytest.raises(ConflictError) as raised:
        _create(controller, seeded, [second, first])

    assert raised.value.message == ENROLLMENT_IN_ANOTHER_LOT_MESSAGE
    assert raised.value.fields == ["enrollment_ids"]
    assert seeded.session.query(Lot).count() == lots
    assert _lot_ids(seeded, second) == [None]


def test_rf_gco_6_enrollment_of_another_campaign_is_refused(controller, seeded):
    own = _enroll(seeded)
    other = _enroll(seeded, "Battipaglia Sole")

    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [own, other])

    assert raised.value.message == ENROLLMENT_NOT_OF_CAMPAIGN_MESSAGE
    assert raised.value.fields == ["enrollment_ids"]
    assert _lot_ids(seeded, own, other) == [None, None]


def test_rf_gco_6_unknown_enrollment_is_refused(controller, seeded):
    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [_enroll(seeded), 999999])

    assert raised.value.message == ENROLLMENT_NOT_OF_CAMPAIGN_MESSAGE


def test_rf_gco_6_withdrawn_enrollment_is_refused(controller, seeded):
    withdrawn = _enroll(seeded, status=EnrollmentStatus.WITHDRAWN)

    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [_enroll(seeded), withdrawn])

    assert raised.value.message == ENROLLMENT_WITHDRAWN_MESSAGE
    assert raised.value.fields == ["enrollment_ids"]


def test_rf_gco_6_enrollments_without_coordinates_are_refused(controller, seeded):
    first = _enroll(seeded, coordinates=(None, None))
    second = _enroll(seeded, coordinates=(40.96, None))

    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [first, second])

    assert raised.value.message == NO_COORDINATES_MESSAGE
    assert raised.value.fields == ["enrollment_ids"]
    assert seeded.session.query(Lot).filter_by(name="Lotto Centro").count() == 0


# Field checks (acceptance criterion: past offers closing date).


def test_rf_gco_6_past_offers_closing_date_is_refused(controller, seeded):
    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [_enroll(seeded)], deadline="2026-12-01")

    assert raised.value.message == OFFERS_CLOSING_DATE_PAST_MESSAGE
    assert raised.value.fields == ["offers_closing_date"]


def test_rf_gco_6_today_offers_closing_date_is_refused(controller, seeded):
    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [_enroll(seeded)], deadline=TODAY)

    assert raised.value.message == OFFERS_CLOSING_DATE_PAST_MESSAGE


def test_rf_gco_6_tomorrow_offers_closing_date_is_accepted(controller, seeded):
    result = _create(controller, seeded, [_enroll(seeded)], deadline="2026-12-03")

    assert result["offers_closing_date"] == "2026-12-03"


@pytest.mark.parametrize(
    ("name", "ids", "deadline", "field", "message"),
    [
        ("", "ok", DEADLINE, "name", LOT_NAME_MISSING_MESSAGE),
        ("   ", "ok", DEADLINE, "name", LOT_NAME_MISSING_MESSAGE),
        (None, "ok", DEADLINE, "name", LOT_NAME_MISSING_MESSAGE),
        ("x" * 256, "ok", DEADLINE, "name", LOT_NAME_TOO_LONG_MESSAGE),
        ("Lotto", [], DEADLINE, "enrollment_ids", ENROLLMENTS_MISSING_MESSAGE),
        ("Lotto", None, DEADLINE, "enrollment_ids", ENROLLMENTS_MISSING_MESSAGE),
        ("Lotto", [0], DEADLINE, "enrollment_ids", ENROLLMENTS_MISSING_MESSAGE),
        ("Lotto", [True], DEADLINE, "enrollment_ids", ENROLLMENTS_MISSING_MESSAGE),
        ("Lotto", ["1"], DEADLINE, "enrollment_ids", ENROLLMENTS_MISSING_MESSAGE),
        ("Lotto", "ok", None, "offers_closing_date", OFFERS_CLOSING_DATE_MESSAGE),
        ("Lotto", "ok", "20/01/2027", "offers_closing_date", OFFERS_CLOSING_DATE_MESSAGE),
        ("Lotto", "ok", "2027-02-30", "offers_closing_date", OFFERS_CLOSING_DATE_MESSAGE),
    ],
)
def test_rf_gco_6_single_invalid_field_has_its_message(
    controller, seeded, name, ids, deadline, field, message
):
    ids = [_enroll(seeded)] if ids == "ok" else ids

    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, ids, name=name, deadline=deadline)

    assert (raised.value.message, raised.value.fields) == (message, [field])


def test_rf_gco_6_invalid_fields_are_reported_together(controller, seeded):
    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [], name="", deadline="2026-01-01")

    assert raised.value.message == LOT_FIELDS_MESSAGE
    assert raised.value.fields == ["name", "enrollment_ids", "offers_closing_date"]


def test_rf_gco_6_fields_are_checked_before_the_enrollments(controller, seeded):
    with pytest.raises(InvalidDataError) as raised:
        _create(controller, seeded, [999999], name="")

    assert raised.value.fields == ["name"]


# Ownership and campaign status.


def test_rf_gco_6_create_lot_on_a_campaign_of_another_municipality_is_forbidden(controller, seeded):
    ottaviano = _campaign(seeded, "Ottaviano Solare 2027")

    with pytest.raises(ForbiddenError) as raised:
        controller.create_lot(_owner(seeded), ottaviano.id, "Lotto", [1], DEADLINE)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE


def test_rf_gco_6_create_lot_on_an_unknown_campaign_is_forbidden(controller, seeded):
    with pytest.raises(ForbiddenError) as raised:
        controller.create_lot(_owner(seeded), 999999, "Lotto", [1], DEADLINE)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE


def test_rf_gco_6_cancelled_campaign_refuses_lots(controller, seeded):
    campaign = _campaign(seeded)
    first = _enroll(seeded)
    campaign.status = CampaignStatus.CANCELLED
    seeded.session.commit()

    with pytest.raises(ConflictError) as raised:
        _create(controller, seeded, [first])

    assert raised.value.message == CAMPAIGN_CANCELLED_MESSAGE
    assert _lot_ids(seeded, first) == [None]


def test_rf_gco_6_closed_campaign_accepts_lots(controller, seeded):
    campaign = _campaign(seeded)
    first = _enroll(seeded)
    campaign.status = CampaignStatus.CLOSED
    seeded.session.commit()

    assert _create(controller, seeded, [first])["status"] == "OPEN"


# Update.


def test_rf_gco_6_update_lot_recomputes_values_and_releases_enrollments(controller, seeded):
    first = _enroll(seeded, system_size=3.0, coordinates=(40.0, 14.0))
    second = _enroll(seeded, system_size=4.0, coordinates=(41.0, 15.0))
    third = _enroll(seeded, "Cicciano Solare", "Impianto + batteria", 5.0, (42.0, 16.0))
    created = _create(controller, seeded, [first, second])

    result = controller.update_lot(_owner(seeded), created["id"], [second, third], "2027-01-25")

    assert result["message"] == LOT_UPDATED_MESSAGE
    assert result["name"] == "Lotto Centro"
    assert (result["member_count"], result["total_power_kwp"]) == (2, 9.0)
    assert (result["latitude"], result["longitude"]) == (41.5, 15.5)
    assert [package["name"] for package in result["packages"]] == [
        "Solo impianto",
        "Impianto + batteria",
    ]
    assert result["offers_closing_date"] == "2027-01-25"
    assert result["enrollment_ids"] == sorted([second, third])
    assert _lot_ids(seeded, first, second, third) == [None, created["id"], created["id"]]
    seeded.session.expire_all()
    saved = seeded.session.get(Lot, created["id"])
    assert (saved.member_count, saved.total_power_kwp) == (2, 9.0)
    assert saved.offers_closing_date == datetime.date(2027, 1, 25)


def test_rf_gco_6_update_lot_refuses_an_enrollment_of_another_lot(controller, seeded):
    first, second = _enroll(seeded), _enroll(seeded)
    _create(controller, seeded, [first], name="Lotto Nord")
    created = _create(controller, seeded, [second])

    with pytest.raises(ConflictError) as raised:
        controller.update_lot(_owner(seeded), created["id"], [second, first], DEADLINE)

    assert raised.value.message == ENROLLMENT_IN_ANOTHER_LOT_MESSAGE


def test_rf_gco_6_update_lot_reports_both_invalid_fields(controller, seeded):
    created = _create(controller, seeded, [_enroll(seeded)])

    with pytest.raises(InvalidDataError) as raised:
        controller.update_lot(_owner(seeded), created["id"], [], "2026-12-02")

    assert raised.value.message == LOT_UPDATE_FIELDS_MESSAGE
    assert raised.value.fields == ["enrollment_ids", "offers_closing_date"]


def test_rf_gco_6_update_refused_when_lot_has_offers(seeded):
    controller = MunicipalityController.default(lambda: TODAY)
    lot_1 = _lot(seeded, "Lotto 1")
    before = (lot_1.member_count, lot_1.offers_closing_date)

    with pytest.raises(ConflictError) as raised:
        controller.update_lot(_owner(seeded, "Ottaviano Solare 2027"), lot_1.id, [1], DEADLINE)

    assert raised.value.message == LOT_HAS_OFFERS_MESSAGE
    seeded.session.expire_all()
    assert (lot_1.member_count, lot_1.offers_closing_date) == before


def test_rf_gco_6_update_refused_when_lot_is_closed(controller, seeded):
    lot_3 = _lot(seeded, "Lotto 3")

    with pytest.raises(ConflictError) as raised:
        controller.update_lot(_owner(seeded, "Ottaviano Solare 2027"), lot_3.id, [1], DEADLINE)

    assert raised.value.message == LOT_CLOSED_MESSAGE


@pytest.mark.parametrize("lot_name", ["Lotto 2", None])
def test_rf_gco_6_update_of_a_foreign_or_unknown_lot_is_forbidden(controller, seeded, lot_name):
    lot_id = _lot(seeded, lot_name).id if lot_name else 999999

    with pytest.raises(ForbiddenError) as raised:
        controller.update_lot(_owner(seeded), lot_id, [1], DEADLINE)

    assert raised.value.message == LOT_NOT_OWNED_MESSAGE


# Delete.


def test_rf_gco_6_delete_lot_releases_its_enrollments(controller, seeded):
    first, second = _enroll(seeded), _enroll(seeded)
    created = _create(controller, seeded, [first, second])

    assert controller.delete_lot(_owner(seeded), created["id"]) is None

    seeded.session.expire_all()
    assert seeded.session.get(Lot, created["id"]) is None
    assert _lot_ids(seeded, first, second) == [None, None]


def test_rf_gco_6_delete_refused_when_lot_has_offers(controller, seeded):
    lot_1 = _lot(seeded, "Lotto 1")
    lot_id = lot_1.id

    with pytest.raises(ConflictError) as raised:
        controller.delete_lot(_owner(seeded, "Ottaviano Solare 2027"), lot_id)

    assert raised.value.message == LOT_HAS_OFFERS_MESSAGE
    seeded.session.expire_all()
    assert seeded.session.get(Lot, lot_id) is not None
    assert seeded.session.query(Enrollment).filter_by(lot_id=lot_id).count() == 8


def test_rf_gco_6_delete_refused_when_lot_is_closed(controller, seeded):
    with pytest.raises(ConflictError) as raised:
        controller.delete_lot(_owner(seeded, "Ottaviano Solare 2027"), _lot(seeded, "Lotto 3").id)

    assert raised.value.message == LOT_CLOSED_MESSAGE


def test_rf_gco_6_delete_of_a_foreign_lot_is_forbidden(controller, seeded):
    lot_id = _lot(seeded, "Lotto 2").id

    with pytest.raises(ForbiddenError) as raised:
        controller.delete_lot(_owner(seeded), lot_id)

    assert raised.value.message == LOT_NOT_OWNED_MESSAGE
    assert seeded.session.get(Lot, lot_id) is not None


# Reads.


def test_rf_gco_6_get_lot_reads_through_the_dao(controller, seeded):
    lot_2 = _lot(seeded, "Lotto 2")

    lot = controller.get_lot(lot_2.id)

    assert (lot.id, lot.campaign.name) == (lot_2.id, "Ottaviano Solare 2027")
    assert controller.get_lot(999999) is None


def test_rf_gco_6_list_campaign_lots_shape(controller, seeded):
    ottaviano = _campaign(seeded, "Ottaviano Solare 2027")

    result = controller.list_campaign_lots(ottaviano.municipality_id, ottaviano.id)

    assert result["campaign"] == {
        "id": ottaviano.id,
        "name": "Ottaviano Solare 2027",
        "status": "OPEN",
        "closing_date": "2027-03-31",
    }
    assert [lot["name"] for lot in result["lots"]] == ["Lotto 1", "Lotto 2", "Lotto 3"]
    assert [lot["has_offers"] for lot in result["lots"]] == [True, False, False]
    assert [len(lot["enrollment_ids"]) for lot in result["lots"]] == [8, 12, 6]
    assert result["lots"][2]["status"] == "CLOSED"
    assert len(result["enrollments"]) == 26
    assert set(result["enrollments"][0]) == {
        "id",
        "enrollment_date",
        "package_id",
        "package",
        "address",
        "lot_id",
        "latitude",
        "longitude",
        "system_size",
    }


def test_rf_gco_6_list_campaign_lots_lists_only_active_enrollments(controller, seeded):
    active = _enroll(seeded)
    _enroll(seeded, status=EnrollmentStatus.WITHDRAWN)
    cicciano = _campaign(seeded)

    result = controller.list_campaign_lots(cicciano.municipality_id, cicciano.id)

    assert result["lots"] == []
    ids = [item["id"] for item in result["enrollments"]]
    assert len(ids) == 11
    assert active in ids
    assert {item["lot_id"] for item in result["enrollments"]} == {None}


@pytest.mark.parametrize("campaign_name", ["Ottaviano Solare 2027", None])
def test_rf_gco_6_list_campaign_lots_of_a_foreign_or_unknown_campaign_is_forbidden(
    controller, seeded, campaign_name
):
    campaign_id = _campaign(seeded, campaign_name).id if campaign_name else 999999

    with pytest.raises(ForbiddenError) as raised:
        controller.list_campaign_lots(_owner(seeded), campaign_id)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE


# Mocked collaborators: ownership reads nothing else, the race on the save, wiring.


@pytest.fixture
def dao():
    return create_autospec(MunicipalityDAOInterface, instance=True)


@pytest.fixture
def citizen():
    return create_autospec(CitizenController, instance=True)


@pytest.fixture
def installer():
    return create_autospec(InstallerController, instance=True)


@pytest.fixture
def mocked(dao, citizen, installer):
    return MunicipalityController(
        dao,
        create_autospec(RegionController, instance=True),
        clock=lambda: TODAY,
        citizen_controller=citizen,
        installer_controller=installer,
    )


def _detail(enrollment_id, lot_id=None):
    return {
        "id": enrollment_id,
        "enrollment_date": "2026-11-23",
        "status": "ACTIVE",
        "package_id": 1,
        "package": "Solo impianto",
        "address": "Via Esempio 1",
        "lot_id": lot_id,
        "latitude": 40.96,
        "longitude": 14.54,
        "system_size": 3.0,
    }


def test_rf_gco_6_foreign_campaign_reads_no_enrollments(mocked, dao, citizen):
    dao.get_campaign.return_value = SimpleNamespace(id=7, municipality_id=4)

    with pytest.raises(ForbiddenError):
        mocked.create_lot(3, 7, "Lotto", [1], DEADLINE)

    citizen.list_campaign_enrollment_details.assert_not_called()
    dao.save_lot.assert_not_called()


def test_rf_gco_6_foreign_lot_reads_no_offers(mocked, dao, installer):
    dao.get_lot.return_value = SimpleNamespace(
        id=5, status=LotStatus.OPEN, campaign=SimpleNamespace(municipality_id=4)
    )

    with pytest.raises(ForbiddenError):
        mocked.delete_lot(3, 5)

    installer.lot_has_offers.assert_not_called()
    dao.delete_lot.assert_not_called()


def test_rf_gco_6_lot_deleted_meanwhile_is_forbidden(mocked, dao, installer):
    dao.get_lot.return_value = SimpleNamespace(
        id=5, status=LotStatus.OPEN, campaign=SimpleNamespace(municipality_id=3)
    )
    installer.lot_has_offers.return_value = False
    dao.delete_lot.return_value = False

    with pytest.raises(ForbiddenError) as raised:
        mocked.delete_lot(3, 5)

    assert raised.value.message == LOT_NOT_OWNED_MESSAGE
    installer.lot_has_offers.assert_called_once_with(5)


def test_rf_gco_6_race_on_the_save_gives_409(mocked, dao, citizen):
    package = Package(id=1, name="Solo impianto", description="")
    dao.get_campaign.return_value = Campaign(
        id=7, municipality_id=3, status=CampaignStatus.OPEN, packages=[package]
    )
    citizen.list_campaign_enrollment_details.return_value = [_detail(11), _detail(12)]
    dao.save_lot.side_effect = ConflictError(
        ENROLLMENT_IN_ANOTHER_LOT_MESSAGE, fields=["enrollment_ids"]
    )

    with pytest.raises(ConflictError) as raised:
        mocked.create_lot(3, 7, "Lotto", [11, 12], DEADLINE)

    assert raised.value.message == ENROLLMENT_IN_ANOTHER_LOT_MESSAGE
    lot, ids = dao.save_lot.call_args.args
    assert ids == [11, 12]
    assert (lot.member_count, lot.total_power_kwp, lot.status) == (2, 6.0, LotStatus.OPEN)
    citizen.list_campaign_enrollment_details.assert_called_once_with(7)


def test_rf_gco_6_default_controller_wires_installer_controller(seeded):
    controller = MunicipalityController.default()
    assert controller.installer_controller is None

    installer = controller._installer()

    assert isinstance(installer, InstallerController)
    assert installer.campaign_lot_view_service.municipality_controller is controller
    assert controller._installer() is installer
    assert controller.citizen_controller is not None


def test_rf_gco_6_constructor_keeps_the_clock_and_region_controller():
    region = create_autospec(RegionController, instance=True)

    controller = MunicipalityController(
        create_autospec(MunicipalityDAOInterface, instance=True), region, clock=lambda: TODAY
    )

    assert controller.clock() == TODAY
    assert controller.region_controller is region

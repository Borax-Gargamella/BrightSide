"""Issue #47: OfferSubmissionService with mocked DAO and controllers.

Frames of docs/spec/test/cp_UC_GI_2.md (UC_GI_2); TC_GI_2_12 (cancel) is a widget test of
the web app. Edit and withdraw (RF_GI_2) are part 3 of the issue.
"""

import datetime
from types import SimpleNamespace
from unittest.mock import create_autospec

import pytest

from dao.installer_dao_interface import InstallerDAOInterface
from errors import (
    ConflictError,
    DataPersistenceError,
    ForbiddenError,
    InvalidDataError,
    UnauthorizedError,
)
from models import Campaign, Lot, LotStatus, Municipality, Offer, OfferStatus, Package
from services.installer.offer_submission_service import (
    ALREADY_SUBMITTED_MESSAGE,
    LOT_OUTSIDE_AREA_MESSAGE,
    NO_OFFER_MESSAGE,
    SAVE_FAILED_MESSAGE,
    SUBMITTED_MESSAGE,
    UPDATED_MESSAGE,
    WITHDRAWN_MESSAGE,
    OfferSubmissionService,
)
from services.installer.offer_validator import DEADLINE_PASSED_MESSAGE
from services.municipality.clock import ROME
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController

VESUVIANA = 2
"""Id of Fotovoltaica Vesuviana S.r.l. (operating area: province of Napoli)."""

LOT_2 = 20
TODAY = datetime.datetime(2027, 3, 10, 11, 0, tzinfo=ROME)
"""Today in the frames, unless they say otherwise."""

VALID = {"price_per_kwp": 1400, "warranty_years": 10, "installation_days": 30}


def lot_2(**changes) -> Lot:
    """«Lotto 2» of «Ottaviano Solare 2027» (Ottaviano, NA): open until 20/03/2027."""
    ottaviano = Municipality(name="Ottaviano", province="NA", region_id=1)
    campaign = Campaign(name="Ottaviano Solare 2027", municipality=ottaviano)
    data = {
        "id": LOT_2,
        "name": "Lotto 2",
        "member_count": 12,
        "total_power_kwp": 54.0,
        "status": LotStatus.OPEN,
        "offers_closing_date": datetime.date(2027, 3, 20),
        "campaign": campaign,
        "packages": [
            Package(id=2, name="Impianto + batteria"),
            Package(id=1, name="Solo impianto"),
        ],
    }
    return Lot(**(data | changes))


def saved_offer(**changes) -> Offer:
    """The offer of Fotovoltaica Vesuviana for «Lotto 2», as the DAO reads it."""
    data = {
        "id": 7,
        "lot_id": LOT_2,
        "installer_id": VESUVIANA,
        "price_per_kwp": 1500.0,
        "warranty_years": 12,
        "installation_days": 40,
        "status": OfferStatus.SUBMITTED,
    }
    return Offer(**(data | changes))


def _with_id(offer: Offer) -> Offer:
    """Save of the mocked DAO: a new offer gets id 7."""
    if offer.id is None:
        offer.id = 7
    return offer


@pytest.fixture
def dao():
    dao = create_autospec(InstallerDAOInterface, instance=True)
    dao.get_offer.return_value = None
    dao.save_offer.side_effect = _with_id
    return dao


@pytest.fixture
def region():
    region = create_autospec(RegionController, instance=True)
    region.get_installer.return_value = SimpleNamespace(
        id=VESUVIANA, region_id=1, operating_area="Napoli"
    )
    return region


@pytest.fixture
def municipality():
    municipality = create_autospec(MunicipalityController, instance=True)
    municipality.get_lot.return_value = lot_2()
    return municipality


@pytest.fixture
def clock():
    """The current time of the service; a test changes `clock.now`."""
    return SimpleNamespace(now=TODAY)


@pytest.fixture
def service(dao, region, municipality, clock):
    return OfferSubmissionService(dao, region, municipality, now=lambda: clock.now)


# Open the form (step 2).


def test_rf_gi_2_start_shows_the_lot_summary(service, municipality):
    result = service.start_offer_submission(VESUVIANA, LOT_2)

    municipality.get_lot.assert_called_once_with(LOT_2)
    assert result == {
        "lot": {
            "id": LOT_2,
            "name": "Lotto 2",
            "campaign": "Ottaviano Solare 2027",
            "municipality": "Ottaviano",
            "member_count": 12,
            "total_power_kwp": 54.0,
            "packages": ["Solo impianto", "Impianto + batteria"],
            "offers_closing_date": "2027-03-20",
        },
        "already_submitted": False,
        "offer": None,
        "message": None,
    }


def test_tc_gi_2_1_deadline_passed_the_form_is_not_shown(service, dao, clock):
    clock.now = datetime.datetime(2027, 3, 21, 9, 0, tzinfo=ROME)

    with pytest.raises(ConflictError) as error:
        service.start_offer_submission(VESUVIANA, LOT_2)

    assert error.value.message == DEADLINE_PASSED_MESSAGE
    dao.get_offer.assert_not_called()


def test_rf_gi_2_start_on_the_last_day_of_the_deadline(service, clock):
    clock.now = datetime.datetime(2027, 3, 20, 23, 50, tzinfo=ROME)

    assert service.start_offer_submission(VESUVIANA, LOT_2)["already_submitted"] is False


def test_tc_gi_2_2_lot_closed_by_the_municipality(service, municipality, dao):
    municipality.get_lot.return_value = lot_2(name="Lotto 3", status=LotStatus.CLOSED)

    with pytest.raises(ConflictError) as error:
        service.start_offer_submission(VESUVIANA, LOT_2)

    assert error.value.message == DEADLINE_PASSED_MESSAGE
    dao.get_offer.assert_not_called()


def test_tc_gi_2_3_offer_already_submitted(service, dao):
    dao.get_offer.return_value = saved_offer()

    result = service.start_offer_submission(VESUVIANA, LOT_2)

    dao.get_offer.assert_called_once_with(VESUVIANA, LOT_2)
    assert result["already_submitted"] is True
    assert result["message"] == ALREADY_SUBMITTED_MESSAGE
    assert result["offer"] == {
        "id": 7,
        "lot_id": LOT_2,
        "price_per_kwp": 1500.0,
        "warranty_years": 12,
        "installation_days": 40,
        "status": "SUBMITTED",
    }


def test_tc_gi_2_3_submit_again_is_refused(service, dao):
    dao.get_offer.return_value = saved_offer()

    with pytest.raises(ConflictError) as error:
        service.submit_offer(VESUVIANA, LOT_2, VALID)

    assert error.value.message == ALREADY_SUBMITTED_MESSAGE
    dao.save_offer.assert_not_called()


def test_rf_gi_2_a_withdrawn_offer_does_not_count_as_submitted(service, dao):
    dao.get_offer.return_value = saved_offer(status=OfferStatus.WITHDRAWN)

    result = service.start_offer_submission(VESUVIANA, LOT_2)

    assert result["already_submitted"] is False
    assert result["offer"] is None


# Area of the installer (SR_1).


def test_rf_gi_2_unknown_lot_is_forbidden(service, municipality, dao):
    municipality.get_lot.return_value = None

    with pytest.raises(ForbiddenError) as error:
        service.start_offer_submission(VESUVIANA, 99)

    assert error.value.message == LOT_OUTSIDE_AREA_MESSAGE
    dao.get_offer.assert_not_called()


@pytest.mark.parametrize(
    ("province", "region_id"),
    [("SA", 1), ("NA", 2)],
    ids=["another province", "another region"],
)
def test_rf_gi_2_lot_outside_the_operating_area(service, municipality, dao, province, region_id):
    municipality.get_lot.return_value.campaign.municipality = Municipality(
        name="Battipaglia", province=province, region_id=region_id
    )

    for call in (
        lambda: service.start_offer_submission(VESUVIANA, LOT_2),
        lambda: service.submit_offer(VESUVIANA, LOT_2, VALID),
        lambda: service.update_offer(VESUVIANA, LOT_2, VALID),
        lambda: service.withdraw_offer(VESUVIANA, LOT_2),
    ):
        with pytest.raises(ForbiddenError):
            call()

    dao.save_offer.assert_not_called()


def test_rf_gi_2_regional_installer_sees_every_province(service, region, municipality):
    region.get_installer.return_value = SimpleNamespace(
        id=1, region_id=1, operating_area="Campania"
    )
    municipality.get_lot.return_value.campaign.municipality.province = "SA"

    assert service.start_offer_submission(1, LOT_2)["lot"]["name"] == "Lotto 2"


def test_rf_gi_2_installer_no_longer_in_the_database(service, region, municipality):
    region.get_installer.return_value = None

    with pytest.raises(UnauthorizedError):
        service.start_offer_submission(VESUVIANA, LOT_2)

    municipality.get_lot.assert_not_called()


# Submit (steps 4-7).


@pytest.mark.parametrize(
    ("frame", "changes", "field"),
    [
        ("TC_GI_2_4", {"price_per_kwp": None}, "price_per_kwp"),
        ("TC_GI_2_5", {"price_per_kwp": "mille"}, "price_per_kwp"),
        ("TC_GI_2_6", {"price_per_kwp": 0}, "price_per_kwp"),
        ("TC_GI_2_7", {"warranty_years": None}, "warranty_years"),
        ("TC_GI_2_8", {"warranty_years": 0}, "warranty_years"),
        ("TC_GI_2_9", {"installation_days": "trenta"}, "installation_days"),
        ("TC_GI_2_10", {"installation_days": -5}, "installation_days"),
    ],
    ids=[f"TC_GI_2_{k}" for k in range(4, 11)],
)
def test_tc_gi_2_4_to_10_invalid_data_saves_nothing(service, dao, frame, changes, field):
    with pytest.raises(InvalidDataError) as error:
        service.submit_offer(VESUVIANA, LOT_2, VALID | changes)

    assert error.value.fields == [field]
    dao.save_offer.assert_not_called()


def test_tc_gi_2_11_deadline_passed_while_filling_in(service, dao, clock):
    clock.now = datetime.datetime(2027, 3, 20, 23, 50, tzinfo=ROME)
    service.start_offer_submission(VESUVIANA, LOT_2)
    clock.now = datetime.datetime(2027, 3, 21, 0, 5, tzinfo=ROME)

    with pytest.raises(ConflictError) as error:
        service.submit_offer(VESUVIANA, LOT_2, VALID)

    assert error.value.message == DEADLINE_PASSED_MESSAGE
    dao.save_offer.assert_not_called()


def test_tc_gi_2_13_save_failed(service, dao):
    dao.save_offer.side_effect = DataPersistenceError()

    with pytest.raises(DataPersistenceError) as error:
        service.submit_offer(VESUVIANA, LOT_2, VALID)

    assert error.value.message == SAVE_FAILED_MESSAGE


def test_tc_gi_2_14_offer_submitted(service, dao):
    result = service.submit_offer(VESUVIANA, LOT_2, VALID)

    saved = dao.save_offer.call_args.args[0]
    assert (saved.lot_id, saved.installer_id) == (LOT_2, VESUVIANA)
    assert saved.status is OfferStatus.SUBMITTED
    assert result == {
        "offer": {
            "id": 7,
            "lot_id": LOT_2,
            "price_per_kwp": 1400.0,
            "warranty_years": 10,
            "installation_days": 30,
            "status": "SUBMITTED",
        },
        "message": SUBMITTED_MESSAGE,
    }


def test_rf_gi_2_submit_on_a_closed_lot(service, municipality, dao):
    municipality.get_lot.return_value = lot_2(status=LotStatus.CLOSED)

    with pytest.raises(ConflictError):
        service.submit_offer(VESUVIANA, LOT_2, VALID)

    dao.save_offer.assert_not_called()


def test_rf_gi_2_a_withdrawn_offer_is_submitted_again_on_the_same_row(service, dao):
    withdrawn = saved_offer(status=OfferStatus.WITHDRAWN)
    dao.get_offer.return_value = withdrawn

    result = service.submit_offer(VESUVIANA, LOT_2, VALID)

    dao.save_offer.assert_called_once_with(withdrawn)
    assert withdrawn.status is OfferStatus.SUBMITTED
    assert withdrawn.price_per_kwp == 1400.0
    assert result["offer"]["id"] == 7


# Edit and withdraw (RF_GI_2, part 3).


def test_rf_gi_2_update_changes_the_submitted_offer(service, dao):
    offer = saved_offer()
    dao.get_offer.return_value = offer

    result = service.update_offer(VESUVIANA, LOT_2, VALID | {"price_per_kwp": 1350.5})

    dao.save_offer.assert_called_once_with(offer)
    assert result["message"] == UPDATED_MESSAGE
    assert result["offer"]["price_per_kwp"] == 1350.5
    assert result["offer"]["warranty_years"] == 10
    assert result["offer"]["status"] == "SUBMITTED"


@pytest.mark.parametrize(
    "offer", [None, saved_offer(status=OfferStatus.WITHDRAWN)], ids=["none", "withdrawn"]
)
def test_rf_gi_2_update_or_withdraw_without_a_submitted_offer(service, dao, offer):
    dao.get_offer.return_value = offer

    for call in (
        lambda: service.update_offer(VESUVIANA, LOT_2, VALID),
        lambda: service.update_offer(VESUVIANA, LOT_2, VALID | {"warranty_years": 2.5}),
        lambda: service.withdraw_offer(VESUVIANA, LOT_2),
    ):
        with pytest.raises(ConflictError) as error:
            call()
        assert error.value.message == NO_OFFER_MESSAGE

    dao.save_offer.assert_not_called()


def test_rf_gi_2_update_or_withdraw_after_the_deadline(service, dao, clock):
    offer = saved_offer()
    dao.get_offer.return_value = offer
    clock.now = datetime.datetime(2027, 3, 21, 0, 5, tzinfo=ROME)

    for call in (
        lambda: service.update_offer(VESUVIANA, LOT_2, VALID),
        lambda: service.withdraw_offer(VESUVIANA, LOT_2),
    ):
        with pytest.raises(ConflictError) as error:
            call()
        assert error.value.message == DEADLINE_PASSED_MESSAGE

    dao.save_offer.assert_not_called()
    assert offer.status is OfferStatus.SUBMITTED
    assert offer.price_per_kwp == 1500.0


def test_rf_gi_2_update_with_invalid_data_changes_nothing(service, dao):
    offer = saved_offer()
    dao.get_offer.return_value = offer

    with pytest.raises(InvalidDataError) as error:
        service.update_offer(VESUVIANA, LOT_2, VALID | {"warranty_years": 2.5})

    assert error.value.fields == ["warranty_years"]
    assert offer.warranty_years == 12
    dao.save_offer.assert_not_called()


def test_rf_gi_2_withdraw_keeps_the_row_as_withdrawn(service, dao):
    offer = saved_offer()
    dao.get_offer.return_value = offer

    result = service.withdraw_offer(VESUVIANA, LOT_2)

    dao.save_offer.assert_called_once_with(offer)
    assert offer.status is OfferStatus.WITHDRAWN
    assert result["message"] == WITHDRAWN_MESSAGE
    assert result["offer"]["status"] == "WITHDRAWN"


def test_rf_gi_2_withdraw_that_cannot_be_saved(service, dao):
    dao.get_offer.return_value = saved_offer()
    dao.save_offer.side_effect = DataPersistenceError()

    with pytest.raises(DataPersistenceError) as error:
        service.withdraw_offer(VESUVIANA, LOT_2)

    assert error.value.message == SAVE_FAILED_MESSAGE

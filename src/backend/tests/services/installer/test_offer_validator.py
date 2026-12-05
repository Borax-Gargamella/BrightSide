"""Part 1 of issue #47: OfferValidator, frames of docs/spec/test/cp_UC_GI_2.md (UC_GI_2)."""

import datetime
import math

import pytest

from errors import ConflictError, InvalidDataError
from models import Lot, LotStatus
from services.installer.offer_validator import DEADLINE_PASSED_MESSAGE, OfferValidator

TODAY = datetime.datetime(2027, 3, 10, 11, 0)
"""Today in the frames, unless they say otherwise."""

VALID = {"price_per_kwp": 1400, "warranty_years": 10, "installation_days": 30}


@pytest.fixture
def lot_2():
    """«Lotto 2» of «Ottaviano Solare 2027»: open, offer deadline 20/03/2027."""
    return Lot(
        name="Lotto 2",
        member_count=12,
        total_power_kwp=54.0,
        status=LotStatus.OPEN,
        offers_closing_date=datetime.date(2027, 3, 20),
    )


@pytest.fixture
def validator():
    return OfferValidator()


def invalid_fields(validator, lot, **changes):
    with pytest.raises(InvalidDataError) as error:
        validator.validate_offer(VALID | changes, lot, TODAY)
    return error.value.fields


def test_tc_gi_2_4_empty_price(validator, lot_2):
    assert invalid_fields(validator, lot_2, price_per_kwp="") == ["price_per_kwp"]
    assert invalid_fields(validator, lot_2, price_per_kwp=None) == ["price_per_kwp"]


def test_tc_gi_2_4_missing_price_key(validator, lot_2):
    data = {"warranty_years": 10, "installation_days": 30}

    with pytest.raises(InvalidDataError) as error:
        validator.validate_offer(data, lot_2, TODAY)

    assert error.value.fields == ["price_per_kwp"]


def test_tc_gi_2_5_price_not_a_number(validator, lot_2):
    assert invalid_fields(validator, lot_2, price_per_kwp="mille") == ["price_per_kwp"]


@pytest.mark.parametrize("price", [0, -1400, math.nan, math.inf, True])
def test_tc_gi_2_6_price_not_greater_than_zero(validator, lot_2, price):
    assert invalid_fields(validator, lot_2, price_per_kwp=price) == ["price_per_kwp"]


@pytest.mark.parametrize("years", ["", None, "dieci", 10.5, False])
def test_tc_gi_2_7_warranty_empty_or_not_a_number(validator, lot_2, years):
    assert invalid_fields(validator, lot_2, warranty_years=years) == ["warranty_years"]


@pytest.mark.parametrize("years", [0, -2])
def test_tc_gi_2_8_warranty_not_greater_than_zero(validator, lot_2, years):
    assert invalid_fields(validator, lot_2, warranty_years=years) == ["warranty_years"]


@pytest.mark.parametrize("days", ["trenta", "", None, 30.5])
def test_tc_gi_2_9_installation_days_empty_or_not_a_number(validator, lot_2, days):
    assert invalid_fields(validator, lot_2, installation_days=days) == ["installation_days"]


@pytest.mark.parametrize("days", [-5, 0])
def test_tc_gi_2_10_installation_days_not_greater_than_zero(validator, lot_2, days):
    assert invalid_fields(validator, lot_2, installation_days=days) == ["installation_days"]


def test_tc_gi_2_11_deadline_passed_while_filling_in(validator, lot_2):
    sent = datetime.datetime(2027, 3, 21, 0, 5)

    with pytest.raises(ConflictError) as error:
        validator.validate_offer(VALID, lot_2, sent)

    assert error.value.message == DEADLINE_PASSED_MESSAGE
    assert error.value.status == 409


def test_tc_gi_2_14_valid_offer_passes(validator, lot_2):
    assert validator.validate_offer(VALID, lot_2, TODAY) is None


def test_rf_gi_2_last_minute_of_the_deadline_day_is_accepted(validator, lot_2):
    last_minute = datetime.datetime(2027, 3, 20, 23, 59)

    assert validator.validate_offer(VALID, lot_2, last_minute) is None


def test_rf_gi_2_whole_numbers_written_with_decimals_are_accepted(validator, lot_2):
    data = {"price_per_kwp": 1399.5, "warranty_years": 10.0, "installation_days": 30.0}

    assert validator.validate_offer(data, lot_2, TODAY) is None


def test_rf_gi_2_every_wrong_field_is_reported_at_once(validator, lot_2):
    assert invalid_fields(
        validator, lot_2, price_per_kwp="", warranty_years=0, installation_days="trenta"
    ) == ["price_per_kwp", "warranty_years", "installation_days"]


def test_rf_gi_2_fields_are_checked_before_the_deadline(validator, lot_2):
    sent = datetime.datetime(2027, 3, 21, 0, 5)

    with pytest.raises(InvalidDataError):
        validator.validate_offer(VALID | {"warranty_years": 0}, lot_2, sent)

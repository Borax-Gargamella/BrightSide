"""Issue #14: input cases of `CampaignValidator` that the test frames do not cover."""

import datetime

import pytest

from errors import InconsistentDatesError, InvalidDataError
from services.municipality.campaign_validator import (
    FIELDS_MESSAGE,
    MIN_ENROLLMENTS_NOT_POSITIVE_MESSAGE,
    MIN_ENROLLMENTS_TOO_LARGE_MESSAGE,
    PACKAGE_INVALID_MESSAGE,
    CampaignValidator,
    parse_date,
)

TODAY = datetime.date(2026, 11, 26)
VALID = {
    "name": "Cicciano Solare",
    "opening_date": "2026-12-01",
    "closing_date": "2026-12-20",
    "min_enrollments": 50,
    "package_ids": [1],
}


@pytest.fixture
def validator():
    return CampaignValidator(clock=lambda: TODAY)


def test_valid_data_passes(validator):
    assert validator.validate_campaign_data(VALID) is None


def test_name_of_255_characters_and_same_day_closing_are_valid(validator):
    data = VALID | {"name": "A" * 255, "closing_date": "2026-12-01"}

    assert validator.validate_campaign_data(data) is None


def test_dates_may_be_date_objects(validator):
    data = VALID | {
        "opening_date": datetime.date(2026, 11, 26),
        "closing_date": datetime.date(2026, 11, 26),
    }

    assert validator.validate_campaign_data(data) is None


def test_every_invalid_field_is_reported_with_the_generic_message(validator):
    with pytest.raises(InvalidDataError) as raised:
        validator.validate_campaign_data({})

    assert raised.value.fields == [
        "name",
        "opening_date",
        "closing_date",
        "min_enrollments",
        "package_ids",
    ]
    assert raised.value.message == FIELDS_MESSAGE


def test_field_errors_come_before_the_date_checks(validator):
    data = VALID | {"opening_date": "2026-11-01", "min_enrollments": -3}

    with pytest.raises(InvalidDataError) as raised:
        validator.validate_campaign_data(data)

    assert raised.value.fields == ["min_enrollments"]


@pytest.mark.parametrize("value", ["50", 50.0, True, None, 2_147_483_648, -1], ids=repr)
def test_min_enrollments_must_be_a_positive_integer(validator, value):
    with pytest.raises(InvalidDataError) as raised:
        validator.validate_campaign_data(VALID | {"min_enrollments": value})

    assert raised.value.fields == ["min_enrollments"]


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (0, MIN_ENROLLMENTS_NOT_POSITIVE_MESSAGE),
        (-1, MIN_ENROLLMENTS_NOT_POSITIVE_MESSAGE),
        (2_147_483_648, MIN_ENROLLMENTS_TOO_LARGE_MESSAGE),
    ],
    ids=repr,
)
def test_min_enrollments_out_of_range_gets_its_own_message(validator, value, message):
    with pytest.raises(InvalidDataError) as raised:
        validator.validate_campaign_data(VALID | {"min_enrollments": value})

    assert raised.value.message == message


def test_largest_min_enrollments_is_valid(validator):
    assert validator.validate_campaign_data(VALID | {"min_enrollments": 2_147_483_647}) is None


@pytest.mark.parametrize("value", [[1, 1], [True], ["1"], [1.0], "1", 1], ids=repr)
def test_package_ids_must_be_distinct_integers(validator, value):
    with pytest.raises(InvalidDataError) as raised:
        validator.validate_campaign_data(VALID | {"package_ids": value})

    assert raised.value.fields == ["package_ids"]
    assert raised.value.message == PACKAGE_INVALID_MESSAGE


@pytest.mark.parametrize(
    "value",
    [
        "01/12/2026",
        "2026-13-01",
        "20261201",
        "2026-W48-2",
        "2026-12-1",
        " 2026-12-01",
        "2026-12-01 ",
        "2026-12-01T00:00",
        "２０２６-12-01",
        20261201,
        "",
    ],
    ids=repr,
)
def test_opening_date_must_be_an_iso_date(validator, value):
    with pytest.raises(InvalidDataError) as raised:
        validator.validate_campaign_data(VALID | {"opening_date": value})

    assert raised.value.fields == ["opening_date"]


def test_opening_date_of_yesterday_is_inconsistent(validator):
    with pytest.raises(InconsistentDatesError):
        validator.validate_campaign_data(VALID | {"opening_date": "2026-11-25"})


def test_parse_date_refuses_date_times():
    assert parse_date(datetime.datetime(2026, 12, 1, 10, 0)) is None
    assert parse_date("2026-12-01") == datetime.date(2026, 12, 1)
    assert parse_date(" 2026-12-01 ") is None
    assert parse_date("2026-02-30") is None

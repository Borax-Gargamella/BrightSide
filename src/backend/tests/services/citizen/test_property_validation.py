"""Part 1 of issue #15: the checks on the data of a property (RF_GCI_1)."""

import math

import pytest

from errors import InvalidDataError
from services.citizen.citizen_controller import (
    ROOF_ORIENTATIONS,
    ROOF_TYPES,
    _validated_property_data,
)

VALID = {
    "address": "Via Roma 10",
    "municipality_id": 1,
    "roof_type": "a falda",
    "roof_orientation": "sud",
    "available_area": 30,
    "contracted_power": 3.0,
}


def invalid_fields(**changes):
    with pytest.raises(InvalidDataError) as error:
        _validated_property_data(VALID | changes)
    return error.value.fields


def test_rf_gci_1_valid_data_are_returned_in_the_saved_form():
    assert _validated_property_data(VALID | {"address": "  Via Roma 10 "}) == {
        "address": "Via Roma 10",
        "municipality_id": 1,
        "roof_type": "a falda",
        "roof_orientation": "sud",
        "available_area": 30.0,
        "contracted_power": 3.0,
    }


def test_rf_gci_1_only_address_and_municipality_are_required():
    assert _validated_property_data({"address": "Via Roma 10", "municipality_id": 1}) == {
        "address": "Via Roma 10",
        "municipality_id": 1,
        "roof_type": None,
        "roof_orientation": None,
        "available_area": None,
        "contracted_power": None,
    }


def test_rf_gci_1_other_keys_are_ignored():
    data = _validated_property_data(VALID | {"annual_consumption": 3200, "citizen_id": 9})

    assert set(data) == {
        "address",
        "municipality_id",
        "roof_type",
        "roof_orientation",
        "available_area",
        "contracted_power",
    }


@pytest.mark.parametrize("address", [None, "", "   ", 10, "x" * 256])
def test_rf_gci_1_missing_or_invalid_address(address):
    assert invalid_fields(address=address) == ["address"]


def test_rf_gci_1_address_of_255_characters_is_accepted():
    assert _validated_property_data(VALID | {"address": "x" * 255})["address"] == "x" * 255


@pytest.mark.parametrize("roof_type", ROOF_TYPES)
def test_rf_gci_1_each_roof_type_is_accepted(roof_type):
    assert _validated_property_data(VALID | {"roof_type": roof_type})["roof_type"] == roof_type


@pytest.mark.parametrize("orientation", ROOF_ORIENTATIONS)
def test_rf_gci_1_each_roof_orientation_is_accepted(orientation):
    data = _validated_property_data(VALID | {"roof_orientation": orientation})

    assert data["roof_orientation"] == orientation


@pytest.mark.parametrize(
    ("field", "written", "saved"),
    [
        ("roof_type", "A falda", "a falda"),
        ("roof_type", "A-Shed", "a shed"),
        ("roof_type", " PIANO ", "piano"),
        ("roof_orientation", "Sud", "sud"),
        ("roof_orientation", "Sud Est", "sud-est"),
        ("roof_orientation", "nordovest", "nord-ovest"),
    ],
)
def test_rf_gci_1_roof_values_ignore_case_spaces_and_hyphens(field, written, saved):
    assert _validated_property_data(VALID | {field: written})[field] == saved


@pytest.mark.parametrize("value", ["Falda inclinata", "", "tetto", 1, ["piano"]])
def test_rf_gci_1_roof_type_outside_the_list(value):
    assert invalid_fields(roof_type=value) == ["roof_type"]


@pytest.mark.parametrize("value", ["sud sud", "south", "", 0])
def test_rf_gci_1_roof_orientation_outside_the_list(value):
    assert invalid_fields(roof_orientation=value) == ["roof_orientation"]


@pytest.mark.parametrize("field", ["available_area", "contracted_power"])
@pytest.mark.parametrize("value", [0, -1, -0.5, "30", True, math.nan, math.inf, 10**400, [3]])
def test_rf_gci_1_area_and_power_must_be_numbers_greater_than_zero(field, value):
    assert invalid_fields(**{field: value}) == [field]


@pytest.mark.parametrize("field", ["available_area", "contracted_power"])
def test_rf_gci_1_small_positive_numbers_are_accepted(field):
    assert _validated_property_data(VALID | {field: 0.1})[field] == 0.1


def test_rf_gci_1_every_invalid_field_is_reported_at_once():
    fields = invalid_fields(
        address="",
        municipality_id=None,
        roof_type="Falda inclinata",
        roof_orientation="south",
        available_area=0,
        contracted_power=-3,
    )

    assert fields == [
        "address",
        "municipality_id",
        "roof_type",
        "roof_orientation",
        "available_area",
        "contracted_power",
    ]


@pytest.mark.parametrize("municipality", [None, "1", 1.0, 1.5, True, 0, -3, [1]])
def test_rf_gci_1_municipality_must_be_a_whole_number_greater_than_zero(municipality):
    assert invalid_fields(municipality_id=municipality) == ["municipality_id"]


def test_rf_gci_1_missing_municipality_is_reported():
    data = dict(VALID)
    del data["municipality_id"]

    with pytest.raises(InvalidDataError) as error:
        _validated_property_data(data)

    assert error.value.fields == ["municipality_id"]

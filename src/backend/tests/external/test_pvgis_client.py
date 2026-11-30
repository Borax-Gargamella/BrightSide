import json
from pathlib import Path

import pytest

from errors import InvalidDataError
from external.pvgis_client import (
    PVCALC_URL,
    PvgisClient,
    orientation_to_azimuth,
    tilt_from_roof_type,
)
from external.pvgis_client_interface import PvgisClientInterface

FIXTURE = Path(__file__).parent / "fixtures" / "pvgis_pvcalc_cicciano.json"
"""Real PVcalc response for Cicciano (40.958, 14.540), 1 kWp, 30 degrees, south."""


@pytest.fixture
def pvcalc_body():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def requests_get(mocker, pvcalc_body):
    response = mocker.Mock(status_code=200)
    response.iter_content.return_value = [json.dumps(pvcalc_body).encode()]
    return mocker.patch("external.pvgis_client.requests.get", return_value=response)


def test_client_implements_the_interface():
    assert isinstance(PvgisClient(), PvgisClientInterface)


def test_annual_yield_per_kwp_reads_e_y_from_the_response(requests_get):
    result = PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, 0.0)

    assert result == pytest.approx(1393.19)
    assert isinstance(result, float)


def test_annual_yield_per_kwp_calls_pvcalc_with_one_kwp_and_14_percent_loss(requests_get):
    PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, -90.0)

    requests_get.assert_called_once()
    args, kwargs = requests_get.call_args
    assert args == (PVCALC_URL,)
    assert kwargs["stream"] is True
    assert kwargs["allow_redirects"] is False
    assert kwargs["params"] == {
        "lat": 40.958,
        "lon": 14.540,
        "peakpower": 1,
        "loss": 14,
        "angle": 30.0,
        "aspect": -90.0,
        "outputformat": "json",
    }


@pytest.mark.parametrize(
    ("orientation", "azimuth"),
    [
        ("sud", 0.0),
        ("est", -90.0),
        ("ovest", 90.0),
        ("nord", 180.0),
        ("sud-est", -45.0),
        ("sud-ovest", 45.0),
        ("nord-est", -135.0),
        ("nord-ovest", 135.0),
    ],
)
def test_orientation_to_azimuth_follows_the_pvgis_convention(orientation, azimuth):
    assert orientation_to_azimuth(orientation) == azimuth


@pytest.mark.parametrize(
    ("orientation", "azimuth"),
    [
        ("Sud", 0.0),
        (" SUD ", 0.0),
        ("Sud-Est", -45.0),
        ("sud est", -45.0),
        ("SudEst", -45.0),
        ("Nord - Ovest", 135.0),
    ],
)
def test_orientation_to_azimuth_ignores_case_spaces_and_hyphens(orientation, azimuth):
    assert orientation_to_azimuth(orientation) == azimuth


@pytest.mark.parametrize("orientation", [None, "", "  ", "sud-sud-est", "south", "nordsud"])
def test_orientation_to_azimuth_rejects_an_unknown_orientation(orientation):
    with pytest.raises(InvalidDataError) as error:
        orientation_to_azimuth(orientation)

    assert error.value.fields == ["roof_orientation"]


@pytest.mark.parametrize(
    ("roof_type", "tilt"),
    [("a falda", 30.0), ("piano", 10.0), ("a shed", 30.0)],
)
def test_tilt_from_roof_type_returns_the_tilt_of_each_type(roof_type, tilt):
    assert tilt_from_roof_type(roof_type) == tilt


@pytest.mark.parametrize(
    ("roof_type", "tilt"),
    [
        ("A falda", 30.0),
        (" a  falda ", 30.0),
        ("a-falda", 30.0),
        ("PIANO", 10.0),
        ("A Shed", 30.0),
        ("a-shed", 30.0),
    ],
)
def test_tilt_from_roof_type_ignores_case_spaces_and_hyphens(roof_type, tilt):
    assert tilt_from_roof_type(roof_type) == tilt


@pytest.mark.parametrize("roof_type", [None, "", "falda", "a cupola", "shed"])
def test_tilt_from_roof_type_rejects_an_unknown_type(roof_type):
    with pytest.raises(InvalidDataError) as error:
        tilt_from_roof_type(roof_type)

    assert error.value.fields == ["roof_type"]

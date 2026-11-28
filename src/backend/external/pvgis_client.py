"""PVGIS connector: yearly production of a photovoltaic system (`RNF_IN_3`).

PVGIS API: https://re.jrc.ec.europa.eu/api/v5_3/PVcalc
"""

import requests

from errors import InvalidDataError
from external.pvgis_client_interface import PvgisClientInterface

PVCALC_URL = "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc"

PEAK_POWER_KWP = 1
"""PVGIS is asked for 1 kWp, so that the result is a yield per kWp."""

SYSTEM_LOSS_PERCENT = 14
"""System losses (cables, inverter, dirt), the PVGIS default."""

AZIMUTH_BY_ORIENTATION = {
    "sud": 0.0,
    "sudest": -45.0,
    "est": -90.0,
    "nordest": -135.0,
    "nord": 180.0,
    "nordovest": 135.0,
    "ovest": 90.0,
    "sudovest": 45.0,
}
"""PVGIS azimuth of each roof orientation, keyed by the normalised Italian name."""

TILT_BY_ROOF_TYPE = {
    "afalda": 30.0,
    "piano": 10.0,
    "ashed": 30.0,
}
"""Panel tilt, in degrees, of each roof type, keyed by the normalised Italian name."""


def _normalise(value: str | None) -> str:
    """Return the value lowercased and without spaces or hyphens; empty when not a string."""
    if not isinstance(value, str):
        return ""
    return "".join(value.lower().replace("-", " ").split())


def orientation_to_azimuth(orientation: str | None) -> float:
    """Return the PVGIS azimuth of a roof orientation.

    Case, spaces and hyphens are ignored, so "Sud", "sud-est" and "Sud Est" are accepted.

    Args:
        orientation: Roof orientation as stored in `Property.roof_orientation`.

    Returns:
        The azimuth in degrees: south 0, east -90, west 90, north 180.

    Raises:
        InvalidDataError: The orientation is missing or not one of the eight compass directions.
    """
    key = _normalise(orientation)
    if key not in AZIMUTH_BY_ORIENTATION:
        raise InvalidDataError("Orientamento del tetto non valido", fields=["roof_orientation"])
    return AZIMUTH_BY_ORIENTATION[key]


def tilt_from_roof_type(roof_type: str | None) -> float:
    """Return the panel tilt used for a roof type.

    Case, spaces and hyphens are ignored, so "A falda", "a-falda" and "A Shed" are accepted.

    Args:
        roof_type: Roof type as stored in `Property.roof_type`.

    Returns:
        The tilt in degrees from the horizontal.

    Raises:
        InvalidDataError: The roof type is missing or not "a falda", "piano" or "a shed".
    """
    key = _normalise(roof_type)
    if key not in TILT_BY_ROOF_TYPE:
        raise InvalidDataError("Tipologia del tetto non valida", fields=["roof_type"])
    return TILT_BY_ROOF_TYPE[key]


class PvgisClient(PvgisClientInterface):
    """PVGIS connector that calls the `PVcalc` API."""

    def annual_yield_per_kwp(
        self, latitude: float, longitude: float, tilt: float, azimuth: float
    ) -> float:
        """Return the yearly production of 1 kWp installed at a location.

        Args:
            latitude: Latitude of the roof, in decimal degrees.
            longitude: Longitude of the roof, in decimal degrees.
            tilt: Tilt of the panels from the horizontal, in degrees.
            azimuth: PVGIS azimuth of the panels (see `orientation_to_azimuth`).

        Returns:
            The production in kWh per kWp per year (`outputs.totals.fixed.E_y`).
        """
        params = {
            "lat": latitude,
            "lon": longitude,
            "peakpower": PEAK_POWER_KWP,
            "loss": SYSTEM_LOSS_PERCENT,
            "angle": tilt,
            "aspect": azimuth,
            "outputformat": "json",
        }
        response = requests.get(PVCALC_URL, params=params)
        return float(response.json()["outputs"]["totals"]["fixed"]["E_y"])

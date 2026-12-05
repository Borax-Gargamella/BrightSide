"""Size of the photovoltaic system of a property (RF_GCI_7, issue #51)."""

import math

from errors import InvalidDataError
from external.pvgis_client import orientation_to_azimuth, tilt_from_roof_type
from external.pvgis_client_interface import PvgisClientInterface
from models.property import Property

AREA_PER_KWP = 6.0
"""Square metres of roof that 1 kWp of panels takes."""

SIZE_STEP = 0.5
"""The size is rounded down to a multiple of this, in kWp."""

MIN_SIZE = 1.0
"""Smallest size suggested, in kWp."""

POWER_NOTE = "La potenza impegnata potrebbe dover essere aumentata"
"""Note when the system for the whole consumption would exceed the contracted power."""

REQUIRED_FIELDS = (
    "roof_type",
    "roof_orientation",
    "available_area",
    "annual_consumption",
    "latitude",
    "longitude",
)
"""Data of `Property` the calculation needs, in the order they are reported."""


class PlantCalculationService:
    """Suggests the size of the photovoltaic system of a property.

    The size covers the yearly consumption with the production that PVGIS estimates for
    the roof, without taking more roof than there is.

    Attributes:
        pvgis: The connector that gives the yearly production of 1 kWp.
    """

    def __init__(self, pvgis: PvgisClientInterface) -> None:
        """Create the service.

        Args:
            pvgis: The PVGIS connector, mocked in the tests.
        """
        self.pvgis = pvgis

    def calculate_plant(self, property: Property) -> dict:
        """Return the suggested system for a property (RF_GCI_7).

        - `annual_yield`: kWh per kWp per year at the property, from PVGIS;
        - `kwp_for_consumption` = `annual_consumption / annual_yield`;
        - `kwp_for_roof` = `available_area / AREA_PER_KWP`;
        - `system_size`: the smaller of the two, rounded down to `SIZE_STEP`, and at least
          `MIN_SIZE`.

        Args:
            property: The property, with roof type and orientation, available area, yearly
                consumption and coordinates; `contracted_power` is optional.

        Returns:
            `{"system_size"` (kWp), `"annual_yield"` (kWh per kWp per year),
            `"estimated_production"` (kWh per year of the suggested system), `"limited_by"`
            (`"consumption"` or `"roof"`, whichever gives the smaller system), `"note"`
            (`POWER_NOTE` when `kwp_for_consumption` exceeds `contracted_power`, else
            None)`}`.

        Raises:
            InvalidDataError: Data missing or not valid, every field listed in `fields`;
                PVGIS is not called. Also coordinates outside the PVGIS coverage
                (`latitude`, `longitude`).
            ExternalServiceError: PVGIS fails or does not answer in time.
        """
        tilt, azimuth = _roof_angles(property)
        annual_yield = self.pvgis.annual_yield_per_kwp(
            property.latitude, property.longitude, tilt, azimuth
        )

        kwp_for_consumption = (
            property.annual_consumption / annual_yield if annual_yield > 0 else math.inf
        )
        kwp_for_roof = property.available_area / AREA_PER_KWP
        limited_by = "consumption" if kwp_for_consumption <= kwp_for_roof else "roof"
        best = min(kwp_for_consumption, kwp_for_roof)
        system_size = max(MIN_SIZE, math.floor(best / SIZE_STEP) * SIZE_STEP)

        power = property.contracted_power
        note = POWER_NOTE if power is not None and kwp_for_consumption > power else None
        return {
            "system_size": system_size,
            "annual_yield": annual_yield,
            "estimated_production": system_size * annual_yield,
            "limited_by": limited_by,
            "note": note,
        }


def _roof_angles(property: Property) -> tuple[float, float]:
    """Check the data the calculation needs and return the tilt and azimuth of the roof.

    Raises:
        InvalidDataError: Every missing or invalid field, in `REQUIRED_FIELDS` order.
    """
    invalid = [field for field in REQUIRED_FIELDS if getattr(property, field) is None]
    for field in ("available_area", "annual_consumption"):
        value = getattr(property, field)
        if value is not None and not (math.isfinite(value) and value > 0):
            invalid.append(field)

    tilt = azimuth = 0.0
    try:
        tilt = tilt_from_roof_type(property.roof_type)
    except InvalidDataError:
        invalid.append("roof_type")
    try:
        azimuth = orientation_to_azimuth(property.roof_orientation)
    except InvalidDataError:
        invalid.append("roof_orientation")

    if invalid:
        raise InvalidDataError(fields=[field for field in REQUIRED_FIELDS if field in invalid])
    return tilt, azimuth

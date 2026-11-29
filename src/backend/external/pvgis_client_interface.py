"""Interface of the PVGIS connector (`docs/conventions.md` section 1.2, `RNF_IN_4`)."""

from abc import ABC, abstractmethod


class PvgisClientInterface(ABC):
    """Photovoltaic production estimates from PVGIS (`RNF_IN_3`, `RF_GCI_7`)."""

    @abstractmethod
    def annual_yield_per_kwp(
        self, latitude: float, longitude: float, tilt: float, azimuth: float
    ) -> float:
        """Return the yearly production of 1 kWp installed at a location.

        Args:
            latitude: Latitude of the roof, in decimal degrees.
            longitude: Longitude of the roof, in decimal degrees.
            tilt: Tilt of the panels from the horizontal, in degrees.
            azimuth: Orientation of the panels in the PVGIS convention: south 0,
                east -90, west 90, north 180.

        Returns:
            The production in kWh per kWp per year.

        Raises:
            InvalidDataError: The coordinates are invalid or outside the PVGIS coverage
                (fields `latitude` and `longitude`).
            ValueError: The tilt is outside 0..90 or the azimuth outside -180..180: a
                programming error, since callers get them from `tilt_from_roof_type` and
                `orientation_to_azimuth`.
            ExternalServiceError: PVGIS fails, does not answer in time, redirects, or returns
                no usable result.
        """

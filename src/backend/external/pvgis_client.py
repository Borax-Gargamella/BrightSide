"""PVGIS connector: yearly production of a photovoltaic system (`RNF_IN_3`).

PVGIS API: https://re.jrc.ec.europa.eu/api/v5_3/PVcalc
"""

import logging
import math
import re
from concurrent.futures import ThreadPoolExecutor

import requests

from errors import ExternalServiceError, InvalidDataError
from external.pvgis_client_interface import PvgisClientInterface

logger = logging.getLogger(__name__)

URLLIB3_LOGGERS = (
    "urllib3",
    "urllib3.connection",
    "urllib3.connectionpool",
    "urllib3.contrib.pyopenssl",
    "urllib3.http2.connection",
    "urllib3.poolmanager",
    "urllib3.response",
    "urllib3.util.retry",
)
"""Loggers of urllib3, the library under `requests`, that get the redaction filter."""

_PVCALC_QUERY = re.compile(r"(/PVcalc)\?[^\s\"']*")


class RedactPvcalcQuery(logging.Filter):
    """Remove the query string of PVcalc URLs from log records.

    urllib3 logs every request URL at DEBUG level, and retries and redirects at higher
    levels. The PVcalc query holds the coordinates of a citizen's home (`RNF_LE_5`), so it
    becomes `<redacted>` before any handler sees the record.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Redact the record in place; never drop it.

        Args:
            record: The log record about to be handled.

        Returns:
            Always True, so the record is still logged.
        """
        message = record.getMessage()
        redacted = _PVCALC_QUERY.sub(r"\1?<redacted>", message)
        if redacted != message:
            record.msg = redacted
            record.args = None
        return True


for _name in URLLIB3_LOGGERS:
    logging.getLogger(_name).addFilter(RedactPvcalcQuery())

PVCALC_URL = "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc"

SERVICE_NAME = "pvgis"
"""Value of `ExternalServiceError.service` for this connector."""

TOTAL_TIMEOUT_SECONDS = 20
"""Seconds after which the whole PVGIS call is abandoned (issue #19), DNS lookup included.

It keeps the backend's answer inside the 30 s of `RNF_PE_1` (conventions 1.2).
"""

CONNECT_TIMEOUT_SECONDS = 5
"""Seconds to wait for the connection to PVGIS."""

READ_TIMEOUT_SECONDS = 15
"""Seconds to wait for each read from PVGIS.

`requests` applies these two limits to each step, not to the whole call: they only make sure
that a call abandoned after `TOTAL_TIMEOUT_SECONDS` also ends in the background.
"""

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="pvgis")
"""Threads that run the PVGIS calls, so that the caller can stop waiting at the deadline."""

UNAVAILABLE_MESSAGE = "Il servizio di calcolo non risponde, riprovare più tardi"
"""Message shown when PVGIS fails, times out or answers without a result."""

OUT_OF_COVERAGE_MESSAGE = (
    "Posizione non coperta dal servizio di calcolo, controllare l'indirizzo dell'immobile"
)
"""Message for invalid coordinates, or coordinates PVGIS rejects (HTTP 400). TODO wording, 4.1."""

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


def _is_number_in_range(value: object, low: float, high: float) -> bool:
    """Return True when the value is a finite number (not a bool) between low and high."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    try:
        number = float(value)
    except OverflowError:
        return False
    return math.isfinite(number) and low <= number <= high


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

        Raises:
            InvalidDataError: The coordinates are outside -90..90 and -180..180, or PVGIS
                rejects them (HTTP 400), for example a point at sea or outside its coverage.
            ValueError: The tilt is outside 0..90 or the azimuth outside -180..180. They come
                from `tilt_from_roof_type` and `orientation_to_azimuth`, so this is a
                programming error, not a user error.
            ExternalServiceError: PVGIS cannot be reached or does not answer within
                `TOTAL_TIMEOUT_SECONDS`, returns
                another HTTP error, or returns no `E_y` that is a finite number >= 0.
        """
        if not (
            _is_number_in_range(latitude, -90, 90) and _is_number_in_range(longitude, -180, 180)
        ):
            raise InvalidDataError(OUT_OF_COVERAGE_MESSAGE, fields=["latitude", "longitude"])
        if not _is_number_in_range(tilt, 0, 90):
            raise ValueError(f"PVGIS tilt must be between 0 and 90 degrees, got {tilt!r}")
        if not _is_number_in_range(azimuth, -180, 180):
            raise ValueError(f"PVGIS azimuth must be between -180 and 180 degrees, got {azimuth!r}")

        params = {
            "lat": latitude,
            "lon": longitude,
            "peakpower": PEAK_POWER_KWP,
            "loss": SYSTEM_LOSS_PERCENT,
            "angle": tilt,
            "aspect": azimuth,
            "outputformat": "json",
        }
        # The logs never get the URL, the parameters or the body: they can hold the location
        # of a citizen's home (RNF_LE_5).
        call = _executor.submit(
            requests.get,
            PVCALC_URL,
            params=params,
            timeout=(CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS),
        )
        try:
            response = call.result(timeout=TOTAL_TIMEOUT_SECONDS)
        except TimeoutError as error:
            call.cancel()
            logger.warning("PVGIS did not answer within %s s", TOTAL_TIMEOUT_SECONDS)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from error
        except requests.RequestException as error:
            logger.warning("PVGIS request failed: %s", type(error).__name__)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from error

        if response.status_code == 400:
            logger.info("PVGIS rejected the location (HTTP 400)")
            raise InvalidDataError(OUT_OF_COVERAGE_MESSAGE, fields=["latitude", "longitude"])
        if not 200 <= response.status_code < 300:
            logger.warning("PVGIS answered HTTP %s", response.status_code)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)

        try:
            annual_yield = response.json()["outputs"]["totals"]["fixed"]["E_y"]
        except (ValueError, KeyError, TypeError) as error:
            logger.warning("PVGIS response without E_y: %s", type(error).__name__)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from error
        if not _is_number_in_range(annual_yield, 0, math.inf):
            logger.warning("PVGIS response with an E_y that is not a finite number >= 0")
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)
        return float(annual_yield)

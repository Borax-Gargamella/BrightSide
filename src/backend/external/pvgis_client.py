"""PVGIS connector: yearly production of a photovoltaic system (`RNF_IN_3`).

PVGIS API: https://re.jrc.ec.europa.eu/api/v5_3/PVcalc
"""

import json
import logging
import math
import re
import threading
import time
from concurrent.futures import Future
from typing import NamedTuple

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
"""Loggers of urllib3, the library under `requests`, that get the redaction filter.

Any other urllib3 logger gets it too: the filter is installed when this module is imported
and checked again before every call, so a logger created later is covered from the next call.
"""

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


def _install_redaction() -> None:
    """Add `RedactPvcalcQuery` to every urllib3 logger that does not have it yet."""
    existing = [
        name
        # A copy: other threads may create loggers meanwhile.
        for name, item in list(logging.Logger.manager.loggerDict.items())
        if (name == "urllib3" or name.startswith("urllib3.")) and isinstance(item, logging.Logger)
    ]
    for name in {*URLLIB3_LOGGERS, *existing}:
        urllib3_logger = logging.getLogger(name)
        if not any(isinstance(item, RedactPvcalcQuery) for item in urllib3_logger.filters):
            urllib3_logger.addFilter(RedactPvcalcQuery())


_install_redaction()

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

`requests` applies these two limits to each step, not to the whole call. The download is
therefore read one byte per read, and the thread closes it once `TOTAL_TIMEOUT_SECONDS` have passed:
a server that sends a byte every few seconds cannot keep the thread and its slot forever.
"""

MAX_RESPONSE_BYTES = 1_000_000
"""Largest PVGIS body read; a normal `PVcalc` answer is about 5 KB."""

MAX_CALLS_IN_FLIGHT = 8
"""PVGIS calls that may still be running at once, abandoned ones included.

Each call runs in its own thread, so a call stuck in the DNS lookup never delays the others.
When this many are still running, PVGIS is clearly unreachable: a new call fails at once
instead of starting another thread, so threads cannot pile up during an outage.
"""

_calls_in_flight = threading.BoundedSemaphore(MAX_CALLS_IN_FLIGHT)
"""Free slots for PVGIS calls; a thread gives its slot back when its call ends."""


class _Reply(NamedTuple):
    """Status code and whole body of a PVGIS answer, read by the call's thread."""

    status_code: int
    body: bytes


class _ResponseTooLargeError(requests.RequestException):
    """PVGIS body larger than `MAX_RESPONSE_BYTES`."""


def _download(get, params: dict, started: float) -> _Reply:
    """Send the PVGIS request and read the whole body, within the total deadline.

    Args:
        get: `requests.get`, read when the call starts so that tests can replace it.
        params: Query parameters of the `PVcalc` request.
        started: `time.monotonic()` when the call started.

    Returns:
        The status code and the body. The body is read only for a 2xx answer: any other
        status is decided by its code alone, so a slow or broken error body cannot turn an
        HTTP 400 (location not covered) into a service failure.

    Raises:
        requests.RequestException: The request failed, the download went past
            `TOTAL_TIMEOUT_SECONDS` (`requests.Timeout`), or the body is too large.
    """
    response = get(
        PVCALC_URL,
        params=params,
        timeout=(CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS),
        stream=True,
        # A redirect would send the coordinates to another address: a 3xx is a failure.
        allow_redirects=False,
    )
    try:
        if not 200 <= response.status_code < 300:
            return _Reply(response.status_code, b"")
        chunks = []
        size = 0
        # One byte per read: a larger read blocks until it is full, so a server that sends
        # a byte every few seconds would never let the deadline below be checked. Reads of
        # one byte return as soon as anything arrives; a 5 KB answer costs nothing.
        for chunk in response.iter_content(chunk_size=1):
            if time.monotonic() - started > TOTAL_TIMEOUT_SECONDS:
                raise requests.Timeout("PVGIS download went past the total deadline")
            size += len(chunk)
            if size > MAX_RESPONSE_BYTES:
                raise _ResponseTooLargeError("PVGIS body larger than MAX_RESPONSE_BYTES")
            chunks.append(chunk)
        return _Reply(response.status_code, b"".join(chunks))
    finally:
        response.close()


def _start_call(params: dict) -> Future:
    """Start a PVGIS request in its own daemon thread and return its future result.

    The thread ends at the latest one read after `TOTAL_TIMEOUT_SECONDS`, or when the DNS
    lookup gives up, and then gives its slot back.

    Args:
        params: Query parameters of the `PVcalc` request.

    Returns:
        The future `_Reply`, or the exception raised by `requests`.

    Raises:
        ExternalServiceError: `MAX_CALLS_IN_FLIGHT` calls are still running.
    """
    _install_redaction()  # urllib3 loggers created since the last call
    slots = _calls_in_flight
    if not slots.acquire(blocking=False):
        logger.warning("PVGIS: %s calls still running, new call refused", MAX_CALLS_IN_FLIGHT)
        raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)
    result: Future = Future()
    get = requests.get
    started = time.monotonic()

    def run() -> None:
        try:
            result.set_result(_download(get, params, started))
        except BaseException as error:  # handed to the caller through the future
            result.set_exception(error)
        finally:
            slots.release()

    try:
        threading.Thread(target=run, name="pvgis-call", daemon=True).start()
    except RuntimeError:
        slots.release()
        logger.warning("PVGIS: could not start a thread for the call")
        raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from None
    return result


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
            ExternalServiceError: PVGIS cannot be reached, does not answer within
                `TOTAL_TIMEOUT_SECONDS` or has `MAX_CALLS_IN_FLIGHT` calls still running, answers
                with a redirect or another HTTP error, or returns no `E_y` that is a finite
                number >= 0.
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
        # of a citizen's home (RNF_LE_5). For the same reason the errors are raised
        # `from None`: the message of a requests exception contains the URL.
        call = _start_call(params)
        try:
            reply = call.result(timeout=TOTAL_TIMEOUT_SECONDS)
        except TimeoutError:
            logger.warning("PVGIS did not answer within %s s", TOTAL_TIMEOUT_SECONDS)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from None
        except Exception as error:  # any failure of the call's thread, requests or not
            logger.warning("PVGIS request failed: %s", type(error).__name__)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from None

        if reply.status_code == 400:
            logger.info("PVGIS rejected the location (HTTP 400)")
            raise InvalidDataError(OUT_OF_COVERAGE_MESSAGE, fields=["latitude", "longitude"])
        if not 200 <= reply.status_code < 300:
            logger.warning("PVGIS answered HTTP %s", reply.status_code)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)

        try:
            annual_yield = json.loads(reply.body)["outputs"]["totals"]["fixed"]["E_y"]
        except (ValueError, KeyError, TypeError, RecursionError) as error:
            logger.warning("PVGIS response without E_y: %s", type(error).__name__)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from None
        if not _is_number_in_range(annual_yield, 0, math.inf):
            logger.warning("PVGIS response with an E_y that is not a finite number >= 0")
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)
        return float(annual_yield)

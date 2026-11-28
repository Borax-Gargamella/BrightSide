"""Map service connector: geocoding with OpenStreetMap Nominatim (`RNF_IN_1`).

Nominatim search API: https://nominatim.org/release-docs/latest/api/Search/
Usage policy: https://operations.osmfoundation.org/policies/nominatim/ (at most one request
per second, and a User-Agent that identifies the application).
"""

import json
import logging
import math
import os
import re
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from typing import NamedTuple

import requests

from errors import ExternalServiceError, InvalidDataError
from external.map_service_client_interface import MapServiceClientInterface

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

_SEARCH_QUERY = re.compile(r"(/search)\?[^\s\"']*")


class RedactSearchQuery(logging.Filter):
    """Remove the query string of Nominatim search URLs from log records.

    urllib3 logs every request URL at DEBUG level. The search query holds a citizen's
    address (`RNF_LE_5`), so it becomes `<redacted>` before any handler sees the record.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Redact the record in place; never drop it.

        Args:
            record: The log record about to be handled.

        Returns:
            Always True, so the record is still logged.
        """
        message = record.getMessage()
        redacted = _SEARCH_QUERY.sub(r"\1?<redacted>", message)
        if redacted != message:
            record.msg = redacted
            record.args = None
        return True


def _install_redaction() -> None:
    """Add `RedactSearchQuery` to every urllib3 logger that does not have it yet."""
    existing = [
        name
        # A copy: other threads may create loggers meanwhile.
        for name, item in list(logging.Logger.manager.loggerDict.items())
        if (name == "urllib3" or name.startswith("urllib3.")) and isinstance(item, logging.Logger)
    ]
    for name in {*URLLIB3_LOGGERS, *existing}:
        urllib3_logger = logging.getLogger(name)
        if not any(isinstance(item, RedactSearchQuery) for item in urllib3_logger.filters):
            urllib3_logger.addFilter(RedactSearchQuery())


_install_redaction()

SEARCH_URL = "https://nominatim.openstreetmap.org/search"

SERVICE_NAME = "maps"
"""Value of `ExternalServiceError.service` for this connector."""

UNAVAILABLE_MESSAGE = "Impossibile connettersi al Servizio Mappe, riprovare più tardi"
"""Message of every map service failure (RAD, UC_GI_1 4.b1)."""

NOT_FOUND_MESSAGE = "Indirizzo non trovato"
"""Message when Nominatim finds no match for the address (issue #11)."""

USER_AGENT_VARIABLE = "MAPS_USER_AGENT"
"""Environment variable with the User-Agent sent to Nominatim (`.env.example`)."""

DEFAULT_USER_AGENT = "BrightSide/0.1"
"""User-Agent used when `MAPS_USER_AGENT` is empty or not set."""

TIMEOUT_SECONDS = 10
"""Seconds to wait for the connection and for each read (issue #11).

`requests` applies this limit to each step, not to the whole call, and nothing limits the
DNS lookup: see `TOTAL_TIMEOUT_SECONDS`.
"""

TOTAL_TIMEOUT_SECONDS = 20
"""Seconds after which the whole Nominatim call is abandoned, DNS lookup included.

The call runs in its own thread, as for PVGIS (conventions 1.2), and the caller stops waiting
after this limit. The thread reads the body one byte per read and closes the download once
the limit has passed, so a server that sends a byte every few seconds cannot keep it alive.
With `MAX_WAIT_SECONDS` before it, the answer comes within 5 + 20 = 25 s, inside the 30 s of
`RNF_PE_1`.
"""

MAX_CALLS_IN_FLIGHT = 4
"""Nominatim calls that callers may be waiting for at once.

A new call takes one of these slots before anything else, waiting for the rate limit
included: when they are all taken, it fails at once (conventions 1.2). A call gives its slot
back when it ends, or when its caller abandons it at `TOTAL_TIMEOUT_SECONDS`.
"""

MAX_ABANDONED_CALLS = 8
"""Abandoned calls whose thread may still be running, for example in a stuck DNS lookup.

`requests` cannot stop a DNS lookup, so an abandoned thread runs until the system resolver
gives up. Its caller gives the slot back at the deadline, so that later calls are not blocked,
and the thread counts here until it ends. When this many are still running, an abandoned call
keeps its slot until its thread ends: threads never exceed
`MAX_CALLS_IN_FLIGHT + MAX_ABANDONED_CALLS`.
"""

MIN_INTERVAL_SECONDS = 1.0
"""Seconds between the start of two Nominatim requests (usage policy, conventions 1.2)."""

MAX_WAIT_SECONDS = 5.0
"""Longest wait before the request starts; beyond it the call is refused.

A caller waits, in order, for its turn (at most `ADMISSION_WAIT_SECONDS`), for its rate slot
(at most `MIN_INTERVAL_SECONDS`: the turn passes on only once the previous request has
started) and for its thread to start the request (whatever is left of the 5 s). A caller
refused at any of these steps sends nothing and gives back its slot and its rate booking.

With `TOTAL_TIMEOUT_SECONDS` after it, the backend answers within 5 + 20 = 25 s, inside the
30 s of `RNF_PE_1`.
"""

ADMISSION_WAIT_SECONDS = MAX_WAIT_SECONDS - 2 * MIN_INTERVAL_SECONDS
"""Longest wait for the turn to book a rate slot and start the request.

It leaves `MIN_INTERVAL_SECONDS` for the rate slot and at least as much for the thread to
start the request, within `MAX_WAIT_SECONDS`.
"""

MAX_RESPONSE_BYTES = 100_000
"""Largest Nominatim body read; an answer with `limit=1` is about 1 KB."""

MAX_FIELD_LENGTH = 200
"""Longest address or municipality name sent to Nominatim."""


class _RateLimiter:
    """Spaces the start of requests by a fixed interval, across threads.

    A caller books the next free slot under a lock and then sleeps until it, outside the
    lock, so calls never overlap their waits and the lock is never held during a request.
    """

    def __init__(
        self,
        interval: float,
        max_wait: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Create a limiter with no request sent yet.

        Args:
            interval: Seconds between the start of two requests.
            max_wait: Longest wait for a slot, in seconds.
            clock: Monotonic clock, replaced in the tests.
            sleep: Sleep function, replaced in the tests.
        """
        self._interval = interval
        self._max_wait = max_wait
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._next_free = -math.inf
        self._last_booking: tuple[float, float] | None = None

    def wait_for_slot(self) -> bool:
        """Wait until the caller may send a request.

        Returns:
            True when the caller may send the request now; False, without waiting, when
            the next free slot is more than `max_wait` seconds away.
        """
        with self._lock:
            now = self._clock()
            start = max(now, self._next_free)
            if start - now > self._max_wait:
                return False
            self._last_booking = (self._next_free, start + self._interval)
            self._next_free = start + self._interval
        if start > now:
            self._sleep(start - now)
        return True

    def cancel_booking(self) -> None:
        """Give back the slot booked by the last `wait_for_slot`, whose request never started.

        The slot goes back only if nothing has moved the next free slot since that booking.
        The caller holds `_admission`, so no other caller can have booked meanwhile.
        """
        with self._lock:
            if self._last_booking is None:
                return
            previous, booked = self._last_booking
            self._last_booking = None
            if self._next_free == booked:
                self._next_free = previous

    def record_start(self) -> None:
        """Move the next free slot to `interval` seconds after now, when a request starts.

        The slot booked by `wait_for_slot` is the earliest start: a request that actually
        starts a little later pushes the next one back by the same amount.
        """
        with self._lock:
            self._last_booking = None  # the booked request started: nothing to give back
            self._next_free = max(self._next_free, self._clock() + self._interval)


_rate_limiter = _RateLimiter(MIN_INTERVAL_SECONDS, MAX_WAIT_SECONDS)
"""One limiter for the whole process: the Nominatim limit is per application."""

_admission = threading.Lock()
"""Held from booking a rate slot until the call's thread has started its request, or the call
is refused and its booking given back.

Only one caller at a time books a slot and starts its request, so requests start in the order
of their slots and at least `MIN_INTERVAL_SECONDS` apart: a caller cannot book an earlier slot
and then start after a later one.
"""


def _required_text(value: object, field: str) -> str:
    """Return the value stripped, or raise `InvalidDataError` on the field.

    Args:
        value: The value given by the caller.
        field: Name of the request field, for the form to highlight.

    Returns:
        The value without leading and trailing spaces.

    Raises:
        InvalidDataError: The value is not a string, is empty or is longer than
            `MAX_FIELD_LENGTH`.
    """
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > MAX_FIELD_LENGTH:
        raise InvalidDataError(fields=[field])
    return text


def _coordinate(value: object, low: float, high: float) -> float | None:
    """Return a Nominatim coordinate (a string or a number) as a float, or None if invalid."""
    if isinstance(value, bool) or not isinstance(value, str | int | float):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(number) or not low <= number <= high:
        return None
    return number


def _now() -> float:
    """Return `time.monotonic()`; a function of its own so that tests can move the clock."""
    return time.monotonic()


_calls_in_flight = threading.BoundedSemaphore(MAX_CALLS_IN_FLIGHT)
"""Free slots for Nominatim calls (`MAX_CALLS_IN_FLIGHT`)."""

_abandoned_calls = threading.BoundedSemaphore(MAX_ABANDONED_CALLS)
"""Free places for abandoned calls whose thread is still running (`MAX_ABANDONED_CALLS`)."""


class _Call:
    """One Nominatim request in its own thread, and who gives its slot back.

    The slot goes back exactly once: when the thread ends, or earlier when the caller
    abandons the call at the deadline and a place for abandoned calls is free. In that case
    the thread gives the abandoned place back instead, when it ends. A call cancelled before
    its request starts never sends it, and its thread gives the slot back when it ends.
    """

    def __init__(self, slots: threading.BoundedSemaphore, start_deadline: float = math.inf) -> None:
        """Create the call, which owns one of `slots`."""
        self.result: Future = Future()
        self.request_started = threading.Event()
        self._slots = slots
        self._start_deadline = start_deadline
        self._abandoned_place: threading.BoundedSemaphore | None = None
        self._finished = False
        self._began = False
        self._cancelled = False
        self._lock = threading.Lock()

    def begin(self) -> bool:
        """Called by the thread right before the request: may it send it?

        Returns:
            True, after setting `request_started`, unless the caller has cancelled the call
            or the start deadline (`time.monotonic()`) has passed: then the call is
            cancelled and its request is never sent.
        """
        with self._lock:
            if self._cancelled or time.monotonic() > self._start_deadline:
                self._cancelled = True
                return False
            self._began = True
        self.request_started.set()
        return True

    def cancel(self) -> bool:
        """Called by the caller when the request has not started in time.

        Returns:
            True when the call is cancelled and its request will never be sent; False when
            the request has started meanwhile, so the call goes on as usual.
        """
        with self._lock:
            if self._began:
                return False
            self._cancelled = True
            return True

    def finish(self) -> None:
        """Called by the thread when the request is over, whatever happened."""
        with self._lock:
            self._finished = True
            abandoned_place = self._abandoned_place
        (abandoned_place or self._slots).release()

    def abandon(self) -> None:
        """Called by the caller at the deadline: give the slot back if possible."""
        places = _abandoned_calls
        with self._lock:
            if self._finished or self._abandoned_place is not None:
                return
            if not places.acquire(blocking=False):
                return  # too many abandoned threads: the slot stays taken until this one ends
            self._abandoned_place = places
        self._slots.release()


class _Reply(NamedTuple):
    """Status code and whole body of a Nominatim answer, read by the call's thread."""

    status_code: int
    body: bytes


class _ResponseTooLargeError(requests.RequestException):
    """Nominatim body larger than `MAX_RESPONSE_BYTES`."""


class _CancelledCallError(Exception):
    """The caller gave up before the request started: nothing was sent."""


def _download(get, params: dict, headers: dict, started: float) -> _Reply:
    """Send the Nominatim request and read the whole body, within the total deadline.

    Args:
        get: `requests.get`, read when the call starts so that tests can replace it.
        params: Query parameters of the search.
        headers: Request headers (User-Agent, Accept-Language).
        started: `_now()` when the call started.

    Returns:
        The status code and the body. The body is read only for a 2xx answer: any other
        status is decided by its code alone.

    Raises:
        requests.RequestException: The request failed, the download went past
            `TOTAL_TIMEOUT_SECONDS` (`requests.Timeout`), or the body is too large.
    """
    response = get(
        SEARCH_URL,
        params=params,
        headers=headers,
        timeout=TIMEOUT_SECONDS,
        stream=True,
        # A redirect would send the address to another server: a 3xx is a failure.
        allow_redirects=False,
    )
    try:
        if not 200 <= response.status_code < 300:
            return _Reply(response.status_code, b"")
        chunks = []
        size = 0
        # One byte per read: a larger read blocks until it is full, so the deadline below
        # would never be checked against a server that trickles bytes. 1 KB costs nothing.
        for chunk in response.iter_content(chunk_size=1):
            if _now() - started > TOTAL_TIMEOUT_SECONDS:
                raise requests.Timeout("Nominatim download went past the total deadline")
            size += len(chunk)
            if size > MAX_RESPONSE_BYTES:
                raise _ResponseTooLargeError("Nominatim body larger than MAX_RESPONSE_BYTES")
            chunks.append(chunk)
        return _Reply(response.status_code, b"".join(chunks))
    finally:
        response.close()


def _refuse(reason: str) -> ExternalServiceError:
    """Log why a call is refused before it starts, and return the error to raise."""
    logger.warning("Map service: %s, new call refused", reason)
    return ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)


def _start_call(params: dict, headers: dict) -> _Call:
    """Admit a Nominatim call and start its request in its own daemon thread.

    In order: a slot of `MAX_CALLS_IN_FLIGHT` (or an immediate refusal), the turn to book a
    rate slot (`ADMISSION_WAIT_SECONDS`), the rate slot itself (`_rate_limiter`), and the
    thread, which starts the request before the turn passes to the next caller, within
    `MAX_WAIT_SECONDS` in all. A refused call sends nothing and gives back its slot and its
    rate booking.

    Args:
        params: Query parameters of the search.
        headers: Request headers (User-Agent, Accept-Language).

    Returns:
        The running call; its `result` is the future `_Reply`, or the exception raised by
        `requests`.

    Raises:
        ExternalServiceError: Every slot is taken, the turn or the rate slot would come
            too late, the thread cannot start, or the request does not start within
            `MAX_WAIT_SECONDS`.
    """
    _install_redaction()  # urllib3 loggers created since the last call
    deadline = time.monotonic() + MAX_WAIT_SECONDS
    slots = _calls_in_flight
    if not slots.acquire(blocking=False):
        raise _refuse(f"{MAX_CALLS_IN_FLIGHT} calls still running")
    handed_to_thread = False
    try:
        if not _admission.acquire(timeout=ADMISSION_WAIT_SECONDS):
            raise _refuse("too many calls waiting for their turn")
        try:
            if not _rate_limiter.wait_for_slot():
                raise _refuse("next rate slot too far away")
            if time.monotonic() > deadline:  # the sleep overran the budget
                _rate_limiter.cancel_booking()
                raise _refuse("rate slot came too late")
            call = _Call(slots, start_deadline=deadline)
            get = requests.get
            started = _now()

            def run() -> None:
                try:
                    # Checked right before the request: a cancelled call never sends it.
                    if not call.begin():
                        raise _CancelledCallError
                    reply = _download(get, params, headers, started)
                    call.result.set_result(reply)
                except BaseException as error:  # handed to the caller through the future
                    call.result.set_exception(error)
                finally:
                    call.request_started.set()
                    call.finish()

            try:
                threading.Thread(target=run, name="maps-call", daemon=True).start()
            except RuntimeError:
                _rate_limiter.cancel_booking()
                raise _refuse("could not start a thread") from None
            handed_to_thread = True  # from here the thread gives the slot back (finish)
            # The next caller books its slot only after this request has started.
            remaining = max(0.0, deadline - time.monotonic())
            call.request_started.wait(timeout=remaining)
            # cancel() is False only when the request has begun, within the deadline.
            if call.cancel():
                _rate_limiter.cancel_booking()
                raise _refuse("request did not start in time")
            _rate_limiter.record_start()
        finally:
            _admission.release()
    finally:
        if not handed_to_thread:
            slots.release()
    return call


class MapServiceClient(MapServiceClientInterface):
    """Map service connector that calls the Nominatim search API."""

    def __init__(self, user_agent: str | None = None) -> None:
        """Create the connector.

        Args:
            user_agent: User-Agent sent to Nominatim. When None, `MAPS_USER_AGENT` is used,
                and `DEFAULT_USER_AGENT` when that is empty or not set.
        """
        configured = user_agent if user_agent is not None else os.environ.get(USER_AGENT_VARIABLE)
        self.user_agent = (configured or "").strip() or DEFAULT_USER_AGENT

    def geocode(self, address: str, municipality: str) -> tuple[float, float]:
        """Return the coordinates of an address in Italy.

        Args:
            address: Street and house number, for example "Via Roma 10".
            municipality: Name of the municipality, for example "Cicciano".

        Returns:
            The latitude and the longitude of the first Nominatim match, in decimal degrees.

        Raises:
            InvalidDataError: The address or the municipality is empty or longer than
                `MAX_FIELD_LENGTH` (on its own field), or Nominatim finds no match
                (`NOT_FOUND_MESSAGE` on `address`).
            ExternalServiceError: `MAX_CALLS_IN_FLIGHT` calls are still running, the
                request could not start within `MAX_WAIT_SECONDS`, Nominatim cannot be reached or
                does not answer within `TOTAL_TIMEOUT_SECONDS`, it answers with a redirect or
                another HTTP error, or the body is not a list of results with valid
                coordinates.
        """
        street = _required_text(address, "address")
        town = _required_text(municipality, "municipality")
        params = {
            "q": f"{street}, {town}",
            "format": "json",
            "countrycodes": "it",
            "limit": 1,
        }
        headers = {"User-Agent": self.user_agent, "Accept-Language": "it"}

        # The logs never get the URL, the parameters or the body: they hold a citizen's
        # address (RNF_LE_5). For the same reason the errors are raised `from None`: the
        # message of a requests exception contains the URL.
        call = _start_call(params, headers)
        try:
            reply = call.result.result(timeout=TOTAL_TIMEOUT_SECONDS)
        except TimeoutError:
            call.abandon()
            logger.warning("Map service did not answer within %s s", TOTAL_TIMEOUT_SECONDS)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from None
        except Exception as error:  # any failure of the call's thread, requests or not
            logger.warning("Map service request failed: %s", type(error).__name__)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from None

        if not 200 <= reply.status_code < 300:
            logger.warning("Map service answered HTTP %s", reply.status_code)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)

        try:
            results = json.loads(reply.body)
        except (ValueError, RecursionError) as error:
            logger.warning("Map service response is not JSON: %s", type(error).__name__)
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE) from None
        if not isinstance(results, list):
            logger.warning("Map service response is not a list")
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)
        if not results:
            logger.info("Map service found no match for the address")
            raise InvalidDataError(NOT_FOUND_MESSAGE, fields=["address"])

        first = results[0]
        if not isinstance(first, dict):
            logger.warning("Map service result is not an object")
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)
        latitude = _coordinate(first.get("lat"), -90, 90)
        longitude = _coordinate(first.get("lon"), -180, 180)
        if latitude is None or longitude is None:
            logger.warning("Map service result without valid coordinates")
            raise ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)
        return latitude, longitude

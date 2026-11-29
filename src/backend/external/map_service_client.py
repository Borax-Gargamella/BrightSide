"""Map service connector: geocoding with OpenStreetMap Nominatim (`RNF_IN_1`).

Nominatim search API: https://nominatim.org/release-docs/latest/api/Search/
Usage policy: https://operations.osmfoundation.org/policies/nominatim/ (at most one request
per second, and a User-Agent that identifies the application).
"""

import contextlib
import json
import logging
import math
import os
import queue
import re
import socket
import sys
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
"""Seconds after which the caller stops waiting for the answer, DNS lookup included.

The request runs in the worker thread (`_Worker`), and the caller stops waiting after this
limit. At the same limit the worker drops the connection (`_RequestDeadline`), so a server
that trickles its headers or its body cannot keep the one worker busy, and a DNS lookup that
answers later never opens a connection. The worker also reads the body one byte per read and
stops once the limit has passed. With `MAX_WAIT_SECONDS` before it, the answer comes within
5 + 20 = 25 s, inside the 30 s of `RNF_PE_1`.
"""

MAX_CALLS_IN_FLIGHT = 4
"""Nominatim calls that may be queued or running at once.

A new call takes one of these slots before anything else: when they are all taken, it fails
at once (conventions 1.2). The worker gives the slot back when it has finished with the call,
whether it sent the request or not.
"""

MIN_INTERVAL_SECONDS = 1.0
"""Seconds between two Nominatim requests (usage policy, conventions 1.2).

The worker waits this long after the start of a request and after its end before it starts
the next one, so requests never overlap and never start closer than this.
"""

MAX_WAIT_SECONDS = 5.0
"""Longest wait before the request starts; beyond it the call is refused.

A caller waits for the worker to reach its call (the calls before it in the queue) and for
its rate slot. When its request has not started within this time, it fails without sending
anything. With `TOTAL_TIMEOUT_SECONDS` after it, the backend answers within 5 + 20 = 25 s,
inside the 30 s of `RNF_PE_1`.
"""

MAX_RESPONSE_BYTES = 100_000
"""Largest Nominatim body read; an answer with `limit=1` is about 1 KB."""

MAX_FIELD_LENGTH = 200
"""Longest address or municipality name sent to Nominatim."""


class _RateLimiter:
    """Spaces the Nominatim requests by a fixed interval.

    Only the worker thread uses it, one call at a time, so the bookings never race; the lock
    only keeps it safe if a test calls it from another thread.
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
            interval: Seconds between two requests.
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
        """Wait until the next request may start.

        Returns:
            True when the request may start now; False, without waiting, when the next free
            slot is more than `max_wait` seconds away.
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
        """
        with self._lock:
            if self._last_booking is None:
                return
            previous, booked = self._last_booking
            self._last_booking = None
            if self._next_free == booked:
                self._next_free = previous

    def record_start(self) -> None:
        """Keep the next slot at least `interval` seconds after now.

        The worker calls it when a request starts and again when it ends: a request that
        starts later than booked, or that takes long, pushes the next one back.
        """
        with self._lock:
            self._last_booking = None  # the booked request started: nothing to give back
            self._next_free = max(self._next_free, self._clock() + self._interval)


_rate_limiter = _RateLimiter(MIN_INTERVAL_SECONDS, MAX_WAIT_SECONDS)
"""One limiter for the whole process: the Nominatim limit is per application."""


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


class _Call:
    """One Nominatim call, queued for the worker, and what the caller and the worker share.

    Everything the worker needs is taken when the caller creates the call (`requests.get`,
    the URL, the limiter, the slots), so a test that replaces them affects only its own calls.
    """

    def __init__(
        self,
        params: dict,
        headers: dict,
        *,
        get: Callable,
        url: str,
        limiter: _RateLimiter,
        slots: threading.BoundedSemaphore,
        start_deadline: float = math.inf,
    ) -> None:
        """Create the call, which owns one of `slots` until the worker has finished with it."""
        self.params = params
        self.headers = headers
        self.get = get
        self.url = url
        self.limiter = limiter
        self.slots = slots
        self.result: Future = Future()
        self.request_started = threading.Event()
        self._start_deadline = start_deadline
        self._began = False
        self._cancelled = False
        self._lock = threading.Lock()

    def expired(self) -> bool:
        """Whether the caller has cancelled the call or its start deadline has passed."""
        with self._lock:
            return self._cancelled or time.monotonic() > self._start_deadline

    def begin(self) -> bool:
        """Called by the worker right before the request: may it send it?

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


class _Reply(NamedTuple):
    """Status code and whole body of a Nominatim answer, read by the worker."""

    status_code: int
    body: bytes


class _ResponseTooLargeError(requests.RequestException):
    """Nominatim body larger than `MAX_RESPONSE_BYTES`."""


class _CancelledCallError(Exception):
    """The call was dropped before its request started: nothing was sent."""


class _DeadlinePassedError(ConnectionError):
    """The total deadline passed before the connection was opened: nothing was sent."""


class _RequestDeadline:
    """Closes the connection of the worker's request once `TOTAL_TIMEOUT_SECONDS` have passed.

    `requests` limits each read to `TIMEOUT_SECONDS` but not the whole call, so a server
    that sends a header byte every few seconds would keep `requests.get` busy for ever, and
    with it the only worker. `requests` gives no access to its socket, so the worker registers
    this object for its thread and `_audit_socket_connect` hands it the socket when the
    connection opens. At the deadline a timer shuts the socket down, which makes the blocked
    read fail at once. A connection that would open after the deadline, for example when a
    stuck DNS lookup finally answers, is refused, so the request is never sent late.
    """

    def __init__(self) -> None:
        """Create the deadline, not yet passed and with no connection yet."""
        self._lock = threading.Lock()
        self._passed = False
        self._sockets: list[socket.socket] = []

    def connecting(self, sock: socket.socket) -> None:
        """Called from the audit hook, in the worker, right before the socket connects.

        Raises:
            _DeadlinePassedError: The deadline has passed: the connection must not open.
        """
        with self._lock:
            if self._passed:
                raise _DeadlinePassedError("Nominatim call went past the total deadline")
            self._sockets.append(sock)

    def expire(self) -> None:
        """Called by the timer at the deadline: drop every connection of the request."""
        with self._lock:
            self._passed = True
            sockets = list(self._sockets)
        for sock in sockets:
            with contextlib.suppress(OSError):  # already closed, or never connected
                sock.shutdown(socket.SHUT_RDWR)


_request_deadline = threading.local()
"""`_RequestDeadline` of the request the current thread is sending, if any."""


def _audit_socket_connect(event: str, args: tuple) -> None:
    """Audit hook (`sys.addaudithook`) that hands the worker's sockets to its deadline.

    Python calls it for every audit event of the process, so it returns at once unless the
    event is `socket.connect` in a thread that is sending a Nominatim request.
    """
    if event != "socket.connect":
        return
    deadline = getattr(_request_deadline, "current", None)
    if deadline is not None:
        deadline.connecting(args[0])


sys.addaudithook(_audit_socket_connect)  # once, at import; audit hooks cannot be removed


def _send_within_deadline(call: "_Call") -> "_Reply":
    """Run `_download` for the call with its connection dropped at the total deadline.

    Raises:
        RuntimeError: The timer cannot be started; nothing is sent.
        requests.RequestException: The request failed or went past the deadline.
    """
    started = _now()
    deadline = _RequestDeadline()
    timer = threading.Timer(TOTAL_TIMEOUT_SECONDS, deadline.expire)
    timer.daemon = True
    timer.start()
    _request_deadline.current = deadline
    try:
        return _download(call.get, call.params, call.headers, started, call.url)
    finally:
        _request_deadline.current = None
        timer.cancel()


def _download(get, params: dict, headers: dict, started: float, url: str = SEARCH_URL) -> _Reply:
    """Send the Nominatim request and read the whole body, within the total deadline.

    Args:
        get: `requests.get`, read when the call is created so that tests can replace it.
        params: Query parameters of the search.
        headers: Request headers (User-Agent, Accept-Language).
        started: `_now()` when the request started.
        url: The search URL, read when the call is created.

    Returns:
        The status code and the body. The body is read only for a 2xx answer: any other
        status is decided by its code alone.

    Raises:
        requests.RequestException: The request failed, the download went past
            `TOTAL_TIMEOUT_SECONDS` (`requests.Timeout`), or the body is too large.
    """
    response = get(
        url,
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


def _run_call(call: _Call) -> None:
    """Send one queued call, or drop it; always settle its future and give its slot back.

    The worker checks the call twice before sending: after the rate wait and right before
    `requests.get` (`_Call.begin`). A call its caller has given up on, or whose 5 s have
    passed, is dropped and nothing is sent. The connection is dropped at
    `TOTAL_TIMEOUT_SECONDS` (`_send_within_deadline`). The limiter is told when the request
    starts and again when it ends, so the next request starts at least `MIN_INTERVAL_SECONDS`
    after both.
    """
    limiter = call.limiter
    try:
        if call.expired():
            raise _CancelledCallError
        if not limiter.wait_for_slot():
            raise _CancelledCallError
        if not call.begin():
            limiter.cancel_booking()
            raise _CancelledCallError
        limiter.record_start()
        try:
            reply = _send_within_deadline(call)
        finally:
            limiter.record_start()  # the next request waits one interval after this one ends
        call.result.set_result(reply)
    except BaseException as error:  # handed to the caller through the future
        call.result.set_exception(error)
    finally:
        call.request_started.set()
        call.slots.release()


class _Worker:
    """The one thread that sends every Nominatim request, one at a time, in queue order.

    Requests never overlap, start in the order the callers queued them, and are at least
    `MIN_INTERVAL_SECONDS` apart (conventions 1.2). The thread starts with the first call and
    is started again if it has ever stopped.
    """

    def __init__(self) -> None:
        """Create the worker with an empty queue and no thread yet."""
        self._queue: queue.SimpleQueue[_Call] = queue.SimpleQueue()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def submit(self, call: _Call) -> None:
        """Queue the call, starting the thread if needed.

        Raises:
            RuntimeError: The thread cannot be started; the call is not queued.
        """
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                thread = threading.Thread(target=self._serve, name="maps-worker", daemon=True)
                thread.start()
                self._thread = thread
            self._queue.put(call)

    def _serve(self) -> None:
        """Run the queued calls forever, in order."""
        while True:
            _run_call(self._queue.get())


_worker = _Worker()
"""One worker for the whole process: the Nominatim limit is per application."""


def _refuse(reason: str) -> ExternalServiceError:
    """Log why a call is refused before it starts, and return the error to raise."""
    logger.warning("Map service: %s, new call refused", reason)
    return ExternalServiceError(SERVICE_NAME, UNAVAILABLE_MESSAGE)


def _start_call(params: dict, headers: dict) -> _Call:
    """Queue a Nominatim call for the worker and wait until its request has started.

    The call first takes a slot of `MAX_CALLS_IN_FLIGHT` (or is refused at once), then waits
    at most `MAX_WAIT_SECONDS` for the worker to start its request. A call refused at any
    step sends nothing.

    Args:
        params: Query parameters of the search.
        headers: Request headers (User-Agent, Accept-Language).

    Returns:
        The running call; its `result` is the future `_Reply`, or the exception raised by
        `requests`.

    Raises:
        ExternalServiceError: Every slot is taken, the worker cannot be started, the rate
            slot would come too late, or the request does not start within
            `MAX_WAIT_SECONDS`.
    """
    _install_redaction()  # urllib3 loggers created since the last call
    deadline = time.monotonic() + MAX_WAIT_SECONDS
    slots = _calls_in_flight
    if not slots.acquire(blocking=False):
        raise _refuse(f"{MAX_CALLS_IN_FLIGHT} calls still running")
    call = _Call(
        params,
        headers,
        get=requests.get,
        url=SEARCH_URL,
        limiter=_rate_limiter,
        slots=slots,
        start_deadline=deadline,
    )
    try:
        _worker.submit(call)
    except RuntimeError:
        slots.release()
        raise _refuse("could not start the worker thread") from None
    # From here the worker gives the slot back, whatever happens to the call.
    call.request_started.wait(timeout=max(0.0, deadline - time.monotonic()))
    # cancel() is False only when the request has begun, within the deadline.
    if call.cancel():
        raise _refuse("request did not start in time")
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
            # The worker drops the connection at the same deadline, then goes on with the queue.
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

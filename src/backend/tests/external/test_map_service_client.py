"""Map service client with `requests` mocked: no real network call (issue #11)."""

import json
import logging
import math
import threading
import time

import pytest
import requests

from errors import ExternalServiceError, InvalidDataError
from external import map_service_client
from external.map_service_client import (
    DEFAULT_USER_AGENT,
    NOT_FOUND_MESSAGE,
    SEARCH_URL,
    UNAVAILABLE_MESSAGE,
    MapServiceClient,
    RedactSearchQuery,
    _RateLimiter,
)
from external.map_service_client_interface import MapServiceClientInterface

CICCIANO = [
    {
        "place_id": 1,
        "lat": "40.9584",
        "lon": "14.5402",
        "display_name": "Via Roma, Cicciano, Napoli, Campania, Italia",
    }
]
"""Shape of a Nominatim `format=json` answer with `limit=1` (fictional values)."""


class FakeClock:
    """Monotonic clock that only moves when `sleep` is called."""

    def __init__(self):
        self.now = 1000.0
        self.sleeps = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Give every test its own limiter on a fake clock, so that no test really sleeps."""
    fake = FakeClock()
    limiter = _RateLimiter(
        map_service_client.MIN_INTERVAL_SECONDS,
        map_service_client.MAX_WAIT_SECONDS,
        clock=fake,
        sleep=fake.sleep,
    )
    monkeypatch.setattr(map_service_client, "_rate_limiter", limiter)
    return fake


@pytest.fixture(autouse=True)
def worker(monkeypatch):
    """Give every test its own worker, so that a request left hanging cannot delay the next."""
    fresh = map_service_client._Worker()
    monkeypatch.setattr(map_service_client, "_worker", fresh)
    return fresh


def nominatim_response(mocker, status_code=200, body=CICCIANO):
    response = mocker.Mock(status_code=status_code)
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    response.iter_content.return_value = [bytes([byte]) for byte in raw]
    return response


@pytest.fixture
def requests_get(mocker):
    return mocker.patch(
        "external.map_service_client.requests.get", return_value=nominatim_response(mocker)
    )


def geocode():
    return MapServiceClient(user_agent="BrightSide-test").geocode("Via Roma 10", "Cicciano")


def test_client_implements_the_interface():
    assert isinstance(MapServiceClient(), MapServiceClientInterface)


def test_geocode_returns_the_coordinates_of_the_first_match(requests_get):
    assert geocode() == (pytest.approx(40.9584), pytest.approx(14.5402))


def test_geocode_asks_nominatim_for_one_result_in_italy(requests_get):
    geocode()

    requests_get.assert_called_once()
    args, kwargs = requests_get.call_args
    assert args == (SEARCH_URL,)
    assert kwargs["params"] == {
        "q": "Via Roma 10, Cicciano",
        "format": "json",
        "countrycodes": "it",
        "limit": 1,
    }
    assert kwargs["headers"]["User-Agent"] == "BrightSide-test"
    assert kwargs["timeout"] == 10
    assert kwargs["stream"] is True
    assert kwargs["allow_redirects"] is False


def test_geocode_closes_the_response(requests_get):
    geocode()

    requests_get.return_value.close.assert_called_once()


def test_user_agent_comes_from_maps_user_agent(monkeypatch):
    monkeypatch.setenv("MAPS_USER_AGENT", "  BrightSide/1.0 (test)  ")

    assert MapServiceClient().user_agent == "BrightSide/1.0 (test)"


@pytest.mark.parametrize("value", [None, "", "   "])
def test_user_agent_falls_back_to_the_default(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("MAPS_USER_AGENT", raising=False)
    else:
        monkeypatch.setenv("MAPS_USER_AGENT", value)

    assert MapServiceClient().user_agent == DEFAULT_USER_AGENT


def test_address_not_found_is_invalid_data_on_address(mocker, requests_get):
    requests_get.return_value = nominatim_response(mocker, body=[])

    with pytest.raises(InvalidDataError) as error:
        geocode()

    assert error.value.message == NOT_FOUND_MESSAGE == "Indirizzo non trovato"
    assert error.value.fields == ["address"]


@pytest.mark.parametrize(
    ("address", "municipality", "field"),
    [
        ("", "Cicciano", "address"),
        ("   ", "Cicciano", "address"),
        (None, "Cicciano", "address"),
        ("x" * 201, "Cicciano", "address"),
        ("Via Roma 10", "", "municipality"),
        ("Via Roma 10", 42, "municipality"),
    ],
)
def test_missing_or_too_long_input_is_refused_without_a_call(
    requests_get, address, municipality, field
):
    with pytest.raises(InvalidDataError) as error:
        MapServiceClient().geocode(address, municipality)

    assert error.value.fields == [field]
    requests_get.assert_not_called()


@pytest.mark.parametrize(
    "failure",
    [requests.Timeout("read timed out"), requests.ConnectionError("refused")],
    ids=["timeout", "connection-error"],
)
def test_timeout_or_connection_error_is_an_external_service_error(requests_get, failure):
    requests_get.side_effect = failure

    with pytest.raises(ExternalServiceError) as error:
        geocode()

    assert error.value.service == "maps"
    assert error.value.message == UNAVAILABLE_MESSAGE
    assert error.value.status == 503
    # Raised `from None`: the requests message, which holds the URL, is not chained.
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__ is True


@pytest.mark.parametrize("status_code", [500, 503, 429, 403, 404, 301, 302])
def test_http_error_or_redirect_is_an_external_service_error(mocker, requests_get, status_code):
    requests_get.return_value = nominatim_response(mocker, status_code=status_code)

    with pytest.raises(ExternalServiceError) as error:
        geocode()

    assert error.value.message == UNAVAILABLE_MESSAGE
    # The status alone decides: the body of an error answer is never read.
    requests_get.return_value.iter_content.assert_not_called()
    requests_get.return_value.close.assert_called_once()


@pytest.mark.parametrize(
    "body",
    [
        b"<html>not json</html>",
        b"",
        {"error": "Unable to geocode"},
        ["not an object"],
        [{"lat": "40.9", "lon": None}],
        [{"lon": "14.5"}],
        [{"lat": "nan", "lon": "14.5"}],
        [{"lat": "91", "lon": "14.5"}],
        [{"lat": "40.9", "lon": "-181"}],
        [{"lat": True, "lon": "14.5"}],
        [{"lat": "1e400", "lon": "14.5"}],
    ],
    ids=[
        "html",
        "empty",
        "object",
        "not-an-object",
        "lon-null",
        "lat-missing",
        "nan",
        "lat-out-of-range",
        "lon-out-of-range",
        "bool",
        "overflow",
    ],
)
def test_unusable_body_is_an_external_service_error(mocker, requests_get, body):
    requests_get.return_value = nominatim_response(mocker, body=body)

    with pytest.raises(ExternalServiceError) as error:
        geocode()

    assert error.value.message == UNAVAILABLE_MESSAGE


def test_numeric_coordinates_are_accepted(mocker, requests_get):
    requests_get.return_value = nominatim_response(mocker, body=[{"lat": 40.5, "lon": 14}])

    assert geocode() == (40.5, 14.0)


def test_body_larger_than_the_limit_is_refused(mocker, requests_get, monkeypatch):
    monkeypatch.setattr(map_service_client, "MAX_RESPONSE_BYTES", 10)

    with pytest.raises(ExternalServiceError):
        geocode()

    requests_get.return_value.close.assert_called_once()


def test_download_past_the_deadline_is_cut(mocker, requests_get, monkeypatch):
    moments = iter([0.0, 0.0, 21.0])
    monkeypatch.setattr(map_service_client, "_now", lambda: next(moments, 21.0))

    with pytest.raises(ExternalServiceError):
        geocode()

    requests_get.return_value.close.assert_called_once()


def test_two_calls_in_a_row_are_spaced_by_at_least_one_second(requests_get, clock):
    geocode()
    geocode()

    assert requests_get.call_count == 2
    assert len(clock.sleeps) == 1
    assert clock.sleeps[0] >= 1.0


def test_no_wait_after_one_second_has_passed(requests_get, clock):
    geocode()
    clock.now += 1.5
    geocode()

    assert clock.sleeps == []


def test_slots_are_booked_one_after_the_other(clock):
    limiter = _RateLimiter(1.0, 5.0, clock=clock, sleep=lambda seconds: None)

    assert [limiter.wait_for_slot() for _ in range(7)] == [True] * 6 + [False]


def test_call_is_refused_at_once_when_the_wait_would_be_too_long(requests_get, clock):
    limiter = map_service_client._rate_limiter
    for _ in range(6):  # books the next 6 s without waiting: the fake sleep is not called
        limiter._next_free = max(limiter._next_free, clock.now) + 1.0

    with pytest.raises(ExternalServiceError) as error:
        geocode()

    assert error.value.message == UNAVAILABLE_MESSAGE
    requests_get.assert_not_called()
    assert clock.sleeps == []


def test_logs_never_hold_the_address(mocker, requests_get, caplog):
    caplog.set_level(logging.DEBUG)
    requests_get.side_effect = requests.ConnectionError(
        "Max retries exceeded with url: /search?q=Via+Roma+10%2C+Cicciano"
    )

    with pytest.raises(ExternalServiceError):
        geocode()

    assert "Roma" not in caplog.text
    assert "Cicciano" not in caplog.text


@pytest.mark.parametrize(
    ("logger_name", "message", "args"),
    [
        (
            "urllib3.connectionpool",
            '%s://%s:%s "%s %s %s" %s %s',
            (
                "https",
                "nominatim.openstreetmap.org",
                443,
                "GET",
                "/search?q=Via+Roma+10%2C+Cicciano&format=json&countrycodes=it&limit=1",
                "HTTP/1.1",
                200,
                512,
            ),
        ),
        (
            "urllib3.util.retry",
            "Incremented Retry for (url='%s'): %r",
            ("/search?q=Via+Roma+10%2C+Cicciano&format=json", "Retry(total=1)"),
        ),
    ],
    ids=["request-debug", "retry-debug"],
)
def test_urllib3_messages_about_the_search_are_redacted(caplog, logger_name, message, args):
    caplog.set_level(logging.DEBUG)

    logging.getLogger(logger_name).debug(message, *args)

    assert "search?<redacted>" in caplog.text
    assert "Roma" not in caplog.text


def test_redaction_reaches_urllib3_loggers_created_later(requests_get):
    late = logging.getLogger("urllib3.late_logger_for_maps_test")
    assert not any(isinstance(item, RedactSearchQuery) for item in late.filters)

    geocode()

    assert any(isinstance(item, RedactSearchQuery) for item in late.filters)


def test_concurrent_calls_start_their_requests_at_least_one_interval_apart(mocker, monkeypatch):
    interval = 0.3
    monkeypatch.setattr(map_service_client, "_rate_limiter", _RateLimiter(interval, 5.0))
    starts = []

    def get(*args, **kwargs):
        starts.append(time.monotonic())
        return nominatim_response(mocker)

    mocker.patch("external.map_service_client.requests.get", side_effect=get)
    gate = threading.Barrier(4)
    errors = []

    def caller():
        gate.wait()
        try:
            geocode()
        except Exception as error:  # reported below
            errors.append(error)

    threads = [threading.Thread(target=caller) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert errors == []
    assert len(starts) == 4
    starts.sort()
    gaps = [later - earlier for earlier, later in zip(starts, starts[1:], strict=False)]
    assert min(gaps) >= interval - 0.035  # Windows clock ticks are 15.6 ms


def test_call_is_refused_at_once_when_every_slot_is_taken(requests_get, clock, monkeypatch):
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    monkeypatch.setattr(map_service_client, "_calls_in_flight", slots)
    limiter = map_service_client._rate_limiter
    limiter._next_free = clock.now + 3.0  # a rate slot would mean a 3 s wait

    with pytest.raises(ExternalServiceError) as error:
        geocode()

    assert error.value.message == UNAVAILABLE_MESSAGE
    requests_get.assert_not_called()
    assert clock.sleeps == []  # refused before waiting for the rate limit
    assert limiter._next_free == clock.now + 3.0  # and nothing booked


def test_second_caller_starts_after_a_first_caller_held_before_its_request(mocker, monkeypatch):
    interval = 0.2
    first_waiting = threading.Event()
    release_first = threading.Event()

    def sleep(seconds):
        if not first_waiting.is_set():  # only the first caller is held here
            first_waiting.set()
            assert release_first.wait(5)
        time.sleep(seconds)

    limiter = _RateLimiter(interval, 5.0, sleep=sleep)
    limiter._next_free = time.monotonic() + 0.05  # the first caller has to wait for its slot
    monkeypatch.setattr(map_service_client, "_rate_limiter", limiter)
    starts = []

    def get(url, params, **kwargs):
        starts.append((params["q"], time.monotonic()))
        return nominatim_response(mocker)

    mocker.patch("external.map_service_client.requests.get", side_effect=get)
    errors = []

    def caller(address):
        try:
            MapServiceClient(user_agent="BrightSide-test").geocode(address, "Cicciano")
        except Exception as error:  # reported below
            errors.append(error)

    first = threading.Thread(target=caller, args=("Via Uno 1",))
    first.start()
    assert first_waiting.wait(5)
    second = threading.Thread(target=caller, args=("Via Due 2",))
    second.start()
    time.sleep(3 * interval)  # the second caller tries to go ahead meanwhile
    assert starts == []
    release_first.set()
    first.join(10)
    second.join(10)

    assert errors == []
    assert [address for address, _ in starts] == ["Via Uno 1, Cicciano", "Via Due 2, Cicciano"]
    assert starts[1][1] - starts[0][1] >= interval - 0.035  # Windows clock ticks are 15.6 ms


def make_call(get=None, slots=None, start_deadline=math.inf):
    """A `_Call` built as `_start_call` builds it, with its own slots."""
    if slots is None:
        slots = threading.BoundedSemaphore(1)
        slots.acquire()
    return map_service_client._Call(
        {"q": "Via Roma 10, Cicciano"},
        {},
        get=get,
        url=SEARCH_URL,
        limiter=map_service_client._rate_limiter,
        slots=slots,
        start_deadline=start_deadline,
    )


def wait_until(condition, limit=5.0):
    deadline = time.monotonic() + limit
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


def test_call_queued_behind_a_stuck_request_fails_at_the_deadline_and_sends_nothing(
    mocker, monkeypatch
):
    monkeypatch.setattr(map_service_client, "MAX_WAIT_SECONDS", 0.3)
    monkeypatch.setattr(map_service_client, "TOTAL_TIMEOUT_SECONDS", 0.2)
    slots = threading.BoundedSemaphore(2)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", slots)
    release = threading.Event()
    sent = []

    def get(url, params, **kwargs):
        sent.append(params["q"])
        assert release.wait(5)  # the first request hangs, as in a stuck DNS lookup
        return nominatim_response(mocker)

    mocker.patch("external.map_service_client.requests.get", side_effect=get)

    with pytest.raises(ExternalServiceError):
        geocode()  # its request started, then its caller stopped waiting
    started = time.monotonic()
    with pytest.raises(ExternalServiceError) as error:
        geocode()  # queued behind the stuck request
    waited = time.monotonic() - started

    assert error.value.message == UNAVAILABLE_MESSAGE
    assert 0.25 <= waited < 1.0
    release.set()
    assert wait_until(lambda: slots._value == 2)  # both slots back once the worker is free
    assert sent == ["Via Roma 10, Cicciano"]  # the dropped call never sent its request


def test_finished_call_gives_its_slot_back_once(mocker):
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    call = make_call(get=mocker.Mock(return_value=nominatim_response(mocker)), slots=slots)

    map_service_client._run_call(call)

    assert call.result.result(0).status_code == 200
    assert slots.acquire(blocking=False)
    slots.release()
    with pytest.raises(ValueError):
        slots.release()  # BoundedSemaphore: a second release would be one too many


def test_dropped_call_sends_nothing_gives_its_slot_back_and_keeps_the_rate(mocker, clock):
    get = mocker.Mock()
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    call = make_call(get=get, slots=slots)
    limiter = map_service_client._rate_limiter
    next_free = limiter._next_free
    assert call.cancel()

    map_service_client._run_call(call)

    get.assert_not_called()
    with pytest.raises(map_service_client._CancelledCallError):
        call.result.result(0)
    assert call.request_started.is_set()  # the caller is never left waiting
    assert slots.acquire(blocking=False)
    assert limiter._next_free == next_free
    assert clock.sleeps == []


def test_worker_start_failure_gives_back_the_slot(mocker, requests_get, monkeypatch):
    slots = threading.BoundedSemaphore(2)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", slots)
    mocker.patch(
        "external.map_service_client.threading.Thread.start",
        side_effect=RuntimeError("can't start new thread"),
    )

    with pytest.raises(ExternalServiceError) as error:
        geocode()

    assert error.value.message == UNAVAILABLE_MESSAGE
    requests_get.assert_not_called()
    assert slots.acquire(blocking=False) and slots.acquire(blocking=False)  # slot given back


def test_request_not_started_in_time_is_refused_and_never_sent_later(
    requests_get, clock, monkeypatch
):
    monkeypatch.setattr(map_service_client, "MAX_WAIT_SECONDS", 0.2)
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", slots)
    limiter = map_service_client._rate_limiter
    next_free = limiter._next_free
    real_start = threading.Thread.start
    held = []
    monkeypatch.setattr(threading.Thread, "start", lambda thread: held.append(thread))

    with pytest.raises(ExternalServiceError) as error:
        geocode()

    assert error.value.message == UNAVAILABLE_MESSAGE
    assert not slots.acquire(blocking=False)  # the queued call still owns the slot
    monkeypatch.setattr(threading.Thread, "start", real_start)

    real_start(held[0])  # the worker finally runs: it must drop the expired call
    assert wait_until(lambda: slots._value == 1)

    requests_get.assert_not_called()
    assert limiter._next_free == next_free  # nothing booked for the dropped call


def test_cancel_after_the_request_began_changes_nothing():
    call = make_call()

    assert call.begin()
    assert not call.cancel()
    assert call.request_started.is_set()


def test_cancelled_call_cannot_begin():
    call = make_call()

    assert call.cancel()
    assert not call.begin()
    assert not call.request_started.is_set()


def test_cancel_booking_keeps_a_slot_moved_by_a_started_request(clock):
    limiter = _RateLimiter(1.0, 5.0, clock=clock, sleep=clock.sleep)
    assert limiter.wait_for_slot()
    limiter.record_start()
    moved = limiter._next_free

    limiter.cancel_booking()  # nothing booked any more: the started request keeps its slot

    assert limiter._next_free == moved


def test_call_that_began_too_late_is_cancelled_and_sends_nothing(mocker):
    get = mocker.Mock()
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    call = make_call(get=get, slots=slots, start_deadline=time.monotonic() - 1)

    assert call.begin() is False
    assert call.cancel() is True  # still cancelled: the caller refuses the call
    map_service_client._run_call(call)
    get.assert_not_called()
    assert slots.acquire(blocking=False)


def test_rate_sleep_past_the_start_deadline_refuses_and_gives_back_the_booking(
    requests_get, monkeypatch
):
    monkeypatch.setattr(map_service_client, "MAX_WAIT_SECONDS", 0.3)
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", slots)
    # The rate sleep overruns the whole budget, as on a loaded machine.
    limiter = _RateLimiter(0.2, 5.0, sleep=lambda seconds: time.sleep(0.5))
    monkeypatch.setattr(map_service_client, "_rate_limiter", limiter)
    limiter._next_free = time.monotonic() + 0.2
    booked_before = limiter._next_free

    with pytest.raises(ExternalServiceError):
        geocode()

    assert wait_until(lambda: slots._value == 1)  # slot given back by the worker
    requests_get.assert_not_called()
    assert limiter._next_free == booked_before  # booking given back


def test_next_request_waits_one_interval_after_the_previous_one_ends(mocker, clock):
    def slow_get(*args, **kwargs):
        clock.now += 3.0  # the answer takes 3 s
        return nominatim_response(mocker)

    mocker.patch("external.map_service_client.requests.get", side_effect=slow_get)

    geocode()
    ended = clock.now
    clock.sleeps.clear()
    geocode()

    assert clock.sleeps == [pytest.approx(1.0)]  # counted from the end, not the start
    assert clock.now == pytest.approx(ended + 1.0 + 3.0)


def test_deadline_shuts_down_the_connection_and_refuses_a_later_one(mocker):
    deadline = map_service_client._RequestDeadline()
    sock = mocker.Mock()
    deadline.connecting(sock)

    deadline.expire()

    sock.shutdown.assert_called_once_with(map_service_client.socket.SHUT_RDWR)
    with pytest.raises(map_service_client._DeadlinePassedError):
        deadline.connecting(mocker.Mock())  # a lookup that answered after the deadline


def test_deadline_ignores_a_socket_already_closed(mocker):
    deadline = map_service_client._RequestDeadline()
    sock = mocker.Mock()
    sock.shutdown.side_effect = OSError("closed")
    deadline.connecting(sock)

    deadline.expire()  # no error


def test_audit_hook_hands_sockets_only_to_a_thread_sending_a_request(mocker):
    deadline = mocker.Mock()
    sock = object()

    map_service_client._audit_socket_connect("socket.connect", (sock, ("127.0.0.1", 80)))
    deadline.connecting.assert_not_called()  # this thread is not sending a request

    map_service_client._request_deadline.current = deadline
    try:
        map_service_client._audit_socket_connect("open", ("file", "r", 0))
        map_service_client._audit_socket_connect("socket.connect", (sock, ("127.0.0.1", 80)))
    finally:
        map_service_client._request_deadline.current = None

    deadline.connecting.assert_called_once_with(sock)

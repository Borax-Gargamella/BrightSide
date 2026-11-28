"""Map service client with `requests` mocked: no real network call (issue #11)."""

import json
import logging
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
    assert min(gaps) >= interval - 0.01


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


def test_call_is_refused_when_its_turn_would_come_too_late(requests_get, monkeypatch):
    monkeypatch.setattr(map_service_client, "ADMISSION_WAIT_SECONDS", 0.1)
    slots = threading.BoundedSemaphore(2)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", slots)
    admission = threading.Lock()
    monkeypatch.setattr(map_service_client, "_admission", admission)
    admission.acquire()  # another caller holds the turn
    try:
        with pytest.raises(ExternalServiceError):
            geocode()
    finally:
        admission.release()

    requests_get.assert_not_called()
    assert slots.acquire(blocking=False) and slots.acquire(blocking=False)  # slot given back


def test_finished_call_gives_its_slot_back_once():
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    call = map_service_client._Call(slots)

    call.finish()
    call.abandon()  # too late: nothing more to give back

    assert slots.acquire(blocking=False)
    assert not slots.acquire(blocking=False)


def test_abandoned_call_gives_its_slot_back_at_once_and_its_place_when_it_ends(monkeypatch):
    places = threading.BoundedSemaphore(1)
    monkeypatch.setattr(map_service_client, "_abandoned_calls", places)
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    call = map_service_client._Call(slots)

    call.abandon()
    assert slots.acquire(blocking=False)  # back at the deadline
    assert not places.acquire(blocking=False)  # the running thread holds the place

    call.finish()
    assert places.acquire(blocking=False)


def test_abandoned_call_keeps_its_slot_when_no_place_is_free(monkeypatch):
    places = threading.BoundedSemaphore(1)
    places.acquire()
    monkeypatch.setattr(map_service_client, "_abandoned_calls", places)
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    call = map_service_client._Call(slots)

    call.abandon()
    assert not slots.acquire(blocking=False)

    call.finish()
    assert slots.acquire(blocking=False)

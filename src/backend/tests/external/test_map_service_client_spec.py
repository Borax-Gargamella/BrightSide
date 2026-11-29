"""Black-box tests of the map service client, written from the specification (issue #11).

Oracles: issue #11 (part 1, acceptance criteria), `docs/conventions.md` section 1.2
("Decided (issue #11), map service") and section 4.1 (`ExternalServiceError`).
`requests.get` is mocked and the module limiter runs on a fake clock: no test sleeps or
touches the network.
"""

import io
import json
import logging

import pytest
import requests

from errors import ExternalServiceError, InvalidDataError
from external import map_service_client
from external.map_service_client import MapServiceClient, _RateLimiter
from external.map_service_client_interface import MapServiceClientInterface

ADDRESS = "Via Roma 10"
MUNICIPALITY = "Cicciano"
MAPS_MESSAGE = "Impossibile connettersi al Servizio Mappe, riprovare più tardi"
NOT_FOUND = "Indirizzo non trovato"

MATCH = [
    {
        "place_id": 7,
        "lat": "40.9584",
        "lon": "14.5402",
        "display_name": "Via Roma, Cicciano, Napoli, Campania, Italia",
    },
]
"""A Nominatim `format=json` answer with one match (fictional values)."""


class FakeResponse:
    """Response of `requests.get` that can be read in any of the usual ways."""

    def __init__(self, status_code=200, body=MATCH):
        self.status_code = status_code
        self._raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.headers = {"Content-Type": "application/json"}
        self.raw = io.BytesIO(self._raw)
        self.closed = False
        self.ok = 200 <= status_code < 300
        self.is_redirect = 300 <= status_code < 400
        self.encoding = "utf-8"

    def iter_content(self, chunk_size=1, decode_unicode=False):
        size = chunk_size or 1
        for start in range(0, len(self._raw), size):
            yield self._raw[start : start + size]

    @property
    def content(self):
        return self._raw

    @property
    def text(self):
        return self._raw.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self._raw)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class FakeClock:
    """Monotonic clock that moves only when the limiter sleeps."""

    def __init__(self, advance=True):
        self.now = 500.0
        self.sleeps = []
        self.advance = advance

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        if self.advance:
            self.now += seconds


def install_limiter(monkeypatch, clock):
    limiter = _RateLimiter(1.0, 5.0, clock=clock, sleep=clock.sleep)
    monkeypatch.setattr(map_service_client, "_rate_limiter", limiter)
    return limiter


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    fake = FakeClock()
    install_limiter(monkeypatch, fake)
    return fake


@pytest.fixture
def get(mocker, clock):
    """Mocked `requests.get` that records the fake time of every request."""
    sent_at = []

    def answer(*args, **kwargs):
        sent_at.append(clock.now)
        return FakeResponse()

    mock = mocker.patch("external.map_service_client.requests.get", side_effect=answer)
    mock.sent_at = sent_at
    return mock


def answer_with(get, response):
    get.side_effect = None
    get.return_value = response


def client():
    return MapServiceClient(user_agent="BrightSide-spec")


def assert_maps_error(excinfo):
    error = excinfo.value
    assert isinstance(error, ExternalServiceError)
    assert error.service == "maps"
    assert error.message == MAPS_MESSAGE
    assert error.status == 503
    assert error.code == "EXTERNAL_SERVICE_ERROR"
    assert error.fields == []


# --- Found -------------------------------------------------------------------------------


def test_spec_client_is_a_map_service_client_interface():
    assert isinstance(client(), MapServiceClientInterface)


def test_spec_found_returns_latitude_and_longitude_as_floats(get):
    result = client().geocode(ADDRESS, MUNICIPALITY)

    assert isinstance(result, tuple)
    assert len(result) == 2
    latitude, longitude = result
    assert isinstance(latitude, float)
    assert isinstance(longitude, float)
    assert latitude == pytest.approx(40.9584)
    assert longitude == pytest.approx(14.5402)
    assert get.call_count == 1


def test_spec_found_takes_the_first_match(get):
    second = {"place_id": 8, "lat": "45.4642", "lon": "9.19", "display_name": "Milano"}
    answer_with(get, FakeResponse(body=[*MATCH, second]))

    assert client().geocode(ADDRESS, MUNICIPALITY) == (
        pytest.approx(40.9584),
        pytest.approx(14.5402),
    )
    assert get.call_count == 1


def test_spec_request_is_a_nominatim_search_in_italy_with_one_result(get):
    client().geocode(ADDRESS, MUNICIPALITY)

    get.assert_called_once()
    args, kwargs = get.call_args
    url = args[0] if args else kwargs["url"]
    assert url == "https://nominatim.openstreetmap.org/search"
    params = kwargs["params"]
    assert params["q"] == "Via Roma 10, Cicciano"
    assert params["format"] == "json"
    assert params["countrycodes"] == "it"
    assert str(params["limit"]) == "1"


def test_spec_request_has_a_ten_second_timeout_and_no_redirects(get):
    client().geocode(ADDRESS, MUNICIPALITY)

    kwargs = get.call_args.kwargs
    assert kwargs["timeout"] in (10, 10.0, (10, 10), (10.0, 10.0))
    assert kwargs["allow_redirects"] is False


def test_spec_user_agent_given_to_the_constructor_is_sent(get):
    client().geocode(ADDRESS, MUNICIPALITY)

    assert get.call_args.kwargs["headers"]["User-Agent"] == "BrightSide-spec"


def test_spec_user_agent_comes_from_maps_user_agent(get, monkeypatch):
    monkeypatch.setenv("MAPS_USER_AGENT", "BrightSide/2.0 (spec)")

    MapServiceClient().geocode(ADDRESS, MUNICIPALITY)

    assert get.call_args.kwargs["headers"]["User-Agent"] == "BrightSide/2.0 (spec)"


@pytest.mark.parametrize("value", [None, ""])
def test_spec_user_agent_defaults_to_brightside_0_1(get, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("MAPS_USER_AGENT", raising=False)
    else:
        monkeypatch.setenv("MAPS_USER_AGENT", value)

    MapServiceClient().geocode(ADDRESS, MUNICIPALITY)

    assert get.call_args.kwargs["headers"]["User-Agent"] == "BrightSide/0.1"


# --- Not found ---------------------------------------------------------------------------


def test_spec_not_found_is_invalid_data_on_address(get):
    answer_with(get, FakeResponse(body=[]))

    with pytest.raises(InvalidDataError) as excinfo:
        client().geocode("Via Inesistente 999", MUNICIPALITY)

    error = excinfo.value
    assert error.message == NOT_FOUND
    assert error.fields == ["address"]
    assert error.status == 400
    assert error.code == "INVALID_DATA"
    assert get.call_count == 1


# --- Invalid input -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("address", "municipality", "field"),
    [
        ("", MUNICIPALITY, "address"),
        (ADDRESS, "", "municipality"),
        ("V" * 201, MUNICIPALITY, "address"),
        (ADDRESS, "C" * 201, "municipality"),
    ],
    ids=["empty-address", "empty-municipality", "long-address", "long-municipality"],
)
def test_spec_empty_or_too_long_input_is_refused_without_a_call(get, address, municipality, field):
    with pytest.raises(InvalidDataError) as excinfo:
        client().geocode(address, municipality)

    assert field in excinfo.value.fields
    assert excinfo.value.status == 400
    assert get.call_count == 0


def test_spec_input_of_exactly_200_characters_is_accepted(get):
    result = client().geocode("V" * 200, "C" * 200)

    assert result == (pytest.approx(40.9584), pytest.approx(14.5402))
    assert get.call_count == 1


# --- Failures of the service -------------------------------------------------------------


@pytest.mark.parametrize(
    "failure",
    [
        requests.Timeout("timed out: https://nominatim.openstreetmap.org/search?q=Via+Roma"),
        requests.ConnectTimeout("connect timeout"),
        requests.ReadTimeout("read timeout"),
        requests.ConnectionError("connection refused"),
        requests.RequestException("anything else"),
    ],
    ids=["timeout", "connect-timeout", "read-timeout", "connection-error", "other"],
)
def test_spec_timeout_or_other_failure_is_an_external_service_error(get, failure):
    get.side_effect = failure

    with pytest.raises(ExternalServiceError) as excinfo:
        client().geocode(ADDRESS, MUNICIPALITY)

    assert_maps_error(excinfo)
    assert get.call_count == 1


def test_spec_requests_error_is_not_chained_to_the_external_service_error(get):
    get.side_effect = requests.Timeout("https://nominatim.openstreetmap.org/search?q=Via+Roma")

    with pytest.raises(ExternalServiceError) as excinfo:
        client().geocode(ADDRESS, MUNICIPALITY)

    assert excinfo.value.__cause__ is None
    assert excinfo.value.__suppress_context__ is True


@pytest.mark.parametrize("status_code", [500, 502, 503, 429, 404, 403, 400, 301, 302, 307])
def test_spec_status_other_than_2xx_is_an_external_service_error(get, status_code):
    answer_with(get, FakeResponse(status_code=status_code))

    with pytest.raises(ExternalServiceError) as excinfo:
        client().geocode(ADDRESS, MUNICIPALITY)

    assert_maps_error(excinfo)
    assert get.call_count == 1


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"",
        {"lat": "40.9584", "lon": "14.5402"},
        "Cicciano",
        [{"display_name": "no coordinates"}],
        [{"lat": "40.9584"}],
        [{"lon": "14.5402"}],
        [{"lat": "abc", "lon": "14.5402"}],
        [{"lat": "40.9584", "lon": None}],
        [{"lat": "95", "lon": "14.5402"}],
        [{"lat": "40.9584", "lon": "200"}],
        [{"lat": "NaN", "lon": "14.5402"}],
        [{"lat": "40.9584", "lon": "inf"}],
        ["not an object"],
    ],
    ids=[
        "not-json",
        "empty-body",
        "object-not-list",
        "string",
        "no-coordinates",
        "no-longitude",
        "no-latitude",
        "latitude-not-a-number",
        "longitude-null",
        "latitude-out-of-range",
        "longitude-out-of-range",
        "latitude-nan",
        "longitude-infinite",
        "result-not-an-object",
    ],
)
def test_spec_body_without_valid_coordinates_is_an_external_service_error(get, body):
    answer_with(get, FakeResponse(body=body))

    with pytest.raises(ExternalServiceError) as excinfo:
        client().geocode(ADDRESS, MUNICIPALITY)

    assert_maps_error(excinfo)


def test_spec_body_over_100_kb_is_refused(get):
    padded = [{**MATCH[0], "display_name": "x" * 150_000}]
    answer_with(get, FakeResponse(body=padded))

    with pytest.raises(ExternalServiceError) as excinfo:
        client().geocode(ADDRESS, MUNICIPALITY)

    assert_maps_error(excinfo)


def test_spec_errors_and_logs_never_hold_the_address(get, caplog):
    caplog.set_level(logging.DEBUG)
    get.side_effect = requests.ConnectionError(
        "https://nominatim.openstreetmap.org/search?q=Via+Segreta+42%2C+Cicciano"
    )

    with pytest.raises(ExternalServiceError) as excinfo:
        client().geocode("Via Segreta 42", MUNICIPALITY)

    assert "Segreta" not in str(excinfo.value)
    assert all("Segreta" not in record.getMessage() for record in caplog.records)


# --- At most one request per second ------------------------------------------------------


def test_spec_two_calls_in_a_row_are_at_least_one_second_apart(get, clock):
    first = client().geocode(ADDRESS, MUNICIPALITY)
    second = client().geocode("Piazza Municipio 1", "Ottaviano")

    assert first == second
    assert get.call_count == 2
    assert get.sent_at[1] - get.sent_at[0] >= 1.0
    assert sum(clock.sleeps) >= 1.0


def test_spec_limit_holds_across_client_instances(get, clock):
    for _ in range(3):
        MapServiceClient(user_agent="BrightSide-spec").geocode(ADDRESS, MUNICIPALITY)

    assert get.call_count == 3
    gaps = [later - earlier for earlier, later in zip(get.sent_at, get.sent_at[1:], strict=False)]
    assert all(gap >= 1.0 for gap in gaps)


def test_spec_no_wait_when_a_second_has_already_passed(get, clock):
    client().geocode(ADDRESS, MUNICIPALITY)
    clock.now += 1.5
    clock.sleeps.clear()

    client().geocode(ADDRESS, MUNICIPALITY)

    assert sum(clock.sleeps) == 0
    assert get.call_count == 2


def test_spec_first_call_does_not_wait(get, clock):
    client().geocode(ADDRESS, MUNICIPALITY)

    assert sum(clock.sleeps) == 0


def test_spec_call_that_would_wait_over_five_seconds_fails_at_once(get, monkeypatch):
    # The clock does not move: as with callers that booked their slots at the same time.
    frozen = FakeClock(advance=False)
    install_limiter(monkeypatch, frozen)

    for _ in range(6):  # waits of 0, 1, 2, 3, 4 and 5 seconds
        client().geocode(ADDRESS, MUNICIPALITY)
    assert get.call_count == 6
    sleeps_before = list(frozen.sleeps)

    with pytest.raises(ExternalServiceError) as excinfo:
        client().geocode(ADDRESS, MUNICIPALITY)  # would wait 6 seconds

    assert_maps_error(excinfo)
    assert get.call_count == 6
    assert frozen.sleeps == sleeps_before


def test_spec_rate_limiter_books_slots_one_second_apart():
    frozen = FakeClock(advance=False)
    limiter = _RateLimiter(1.0, 5.0, clock=frozen, sleep=frozen.sleep)

    results = [limiter.wait_for_slot() for _ in range(6)]

    assert results == [True] * 6
    assert sum(frozen.sleeps) == pytest.approx(0 + 1 + 2 + 3 + 4 + 5)
    assert max(frozen.sleeps, default=0) <= 5.0


def test_spec_rate_limiter_refuses_without_waiting_past_max_wait():
    frozen = FakeClock(advance=False)
    limiter = _RateLimiter(1.0, 5.0, clock=frozen, sleep=frozen.sleep)
    for _ in range(6):
        limiter.wait_for_slot()
    sleeps_before = list(frozen.sleeps)

    assert limiter.wait_for_slot() is False
    assert frozen.sleeps == sleeps_before


def test_spec_module_limits_match_the_specification():
    assert map_service_client.MIN_INTERVAL_SECONDS == 1
    assert map_service_client.MAX_WAIT_SECONDS == 5
    assert map_service_client.TIMEOUT_SECONDS == 10
    assert map_service_client.MAX_FIELD_LENGTH == 200
    assert map_service_client.MAX_RESPONSE_BYTES in (100_000, 102_400)
    assert map_service_client.SEARCH_URL == "https://nominatim.openstreetmap.org/search"
    assert map_service_client.SERVICE_NAME == "maps"
    assert map_service_client.UNAVAILABLE_MESSAGE == MAPS_MESSAGE
    assert map_service_client.NOT_FOUND_MESSAGE == NOT_FOUND
    assert map_service_client.DEFAULT_USER_AGENT == "BrightSide/0.1"

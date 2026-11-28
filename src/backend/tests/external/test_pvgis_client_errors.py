import json
import logging
import math
import threading
import time
import traceback

import pytest
import requests

from errors import ExternalServiceError, InvalidDataError
from external.pvgis_client import (
    CONNECT_TIMEOUT_SECONDS,
    READ_TIMEOUT_SECONDS,
    TOTAL_TIMEOUT_SECONDS,
    PvgisClient,
)

UNAVAILABLE = "Il servizio di calcolo non risponde, riprovare più tardi"


def mock_response(mocker, status_code, body=None, raw=None):
    """Streamed response: `raw` bytes as they are, otherwise `body` encoded as JSON."""
    response = mocker.Mock(status_code=status_code)
    content = raw if raw is not None else json.dumps(body).encode()
    response.iter_content.return_value = [content]
    return response


def call_pvgis():
    return PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, 0.0)


def assert_pvgis_unavailable(error):
    assert error.service == "pvgis"
    assert error.status == 503
    assert error.code == "EXTERNAL_SERVICE_ERROR"
    assert error.message == UNAVAILABLE


def test_request_uses_5_seconds_to_connect_and_15_per_read(mocker):
    body = {"outputs": {"totals": {"fixed": {"E_y": 1393.19}}}}
    get = mocker.patch(
        "external.pvgis_client.requests.get", return_value=mock_response(mocker, 200, body)
    )

    call_pvgis()

    assert (CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS) == (5, 15)
    assert get.call_args.kwargs["timeout"] == (5, 15)


def test_timeout_raises_external_service_error(mocker):
    mocker.patch(
        "external.pvgis_client.requests.get", side_effect=requests.Timeout("read timed out")
    )

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)


def test_connection_error_raises_external_service_error(mocker):
    mocker.patch(
        "external.pvgis_client.requests.get",
        side_effect=requests.ConnectionError("name resolution failed"),
    )

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)


@pytest.mark.parametrize("status_code", [500, 502, 503, 404, 429, 301, 302, 307])
def test_http_error_raises_external_service_error(mocker, status_code):
    mocker.patch(
        "external.pvgis_client.requests.get",
        return_value=mock_response(mocker, status_code, {"message": "Internal error"}),
    )

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)


def test_http_400_raises_invalid_data_error_on_the_coordinates(mocker):
    body = {"message": "Location over the sea. Please, select another location", "status": 400}
    mocker.patch(
        "external.pvgis_client.requests.get", return_value=mock_response(mocker, 400, body)
    )

    with pytest.raises(InvalidDataError) as error:
        call_pvgis()

    assert error.value.status == 400
    assert error.value.fields == ["latitude", "longitude"]
    assert error.value.message == (
        "Posizione non coperta dal servizio di calcolo, controllare l'indirizzo dell'immobile"
    )


@pytest.mark.parametrize(
    "body",
    [
        {"outputs": {"totals": {"fixed": {"E_d": 3.82}}}},
        {"outputs": {"totals": {}}},
        {"inputs": {}},
        {"outputs": {"totals": {"fixed": {"E_y": None}}}},
        {"outputs": {"totals": {"fixed": {"E_y": "n/a"}}}},
        {"outputs": {"totals": {"fixed": {"E_y": "1393.19"}}}},
        {"outputs": {"totals": {"fixed": {"E_y": True}}}},
        {"outputs": {"totals": {"fixed": {"E_y": math.nan}}}},
        {"outputs": {"totals": {"fixed": {"E_y": math.inf}}}},
        {"outputs": {"totals": {"fixed": {"E_y": -1.0}}}},
        {"outputs": {"totals": {"fixed": {"E_y": 10**400}}}},
        [],
    ],
    ids=[
        "no-e-y",
        "no-fixed",
        "no-outputs",
        "e-y-null",
        "e-y-text",
        "e-y-numeric-text",
        "e-y-bool",
        "e-y-nan",
        "e-y-infinite",
        "e-y-negative",
        "e-y-huge",
        "not-an-object",
    ],
)
def test_response_without_e_y_raises_external_service_error(mocker, body):
    mocker.patch(
        "external.pvgis_client.requests.get", return_value=mock_response(mocker, 200, body)
    )

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)


def test_body_that_is_not_json_raises_external_service_error(mocker):
    response = mock_response(mocker, 200, raw=b"<html>PVGIS maintenance</html>")
    mocker.patch("external.pvgis_client.requests.get", return_value=response)

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)


def test_integer_e_y_is_returned_as_float(mocker):
    body = {"outputs": {"totals": {"fixed": {"E_y": 1393}}}}
    mocker.patch(
        "external.pvgis_client.requests.get", return_value=mock_response(mocker, 200, body)
    )

    result = call_pvgis()

    assert result == 1393.0
    assert isinstance(result, float)


@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [(90.5, 14.54), (-91.0, 14.54), (40.958, 180.5), (math.nan, 14.54), (40.958, None), (True, 1)],
)
def test_invalid_coordinates_raise_invalid_data_error_without_calling_pvgis(
    mocker, latitude, longitude
):
    get = mocker.patch("external.pvgis_client.requests.get")

    with pytest.raises(InvalidDataError) as error:
        PvgisClient().annual_yield_per_kwp(latitude, longitude, 30.0, 0.0)

    assert error.value.fields == ["latitude", "longitude"]
    get.assert_not_called()


@pytest.mark.parametrize(
    ("tilt", "azimuth"),
    [(-1.0, 0.0), (90.5, 0.0), (math.nan, 0.0), (30.0, -180.5), (30.0, 181.0), (30.0, None)],
)
def test_tilt_or_azimuth_out_of_range_is_a_programming_error(mocker, tilt, azimuth):
    get = mocker.patch("external.pvgis_client.requests.get")

    with pytest.raises(ValueError):
        PvgisClient().annual_yield_per_kwp(40.958, 14.540, tilt, azimuth)

    get.assert_not_called()


@pytest.mark.parametrize(("tilt", "azimuth"), [(0.0, -180.0), (90.0, 180.0), (0, 0)])
def test_tilt_and_azimuth_limits_are_accepted(mocker, tilt, azimuth):
    body = {"outputs": {"totals": {"fixed": {"E_y": 820.61}}}}
    mocker.patch(
        "external.pvgis_client.requests.get", return_value=mock_response(mocker, 200, body)
    )

    assert PvgisClient().annual_yield_per_kwp(40.958, 14.540, tilt, azimuth) == 820.61


def test_logs_never_contain_the_coordinates(mocker, caplog):
    url = "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc?lat=40.958&lon=14.54"
    mocker.patch(
        "external.pvgis_client.requests.get",
        side_effect=[
            requests.ConnectionError(f"Max retries exceeded with url: {url}"),
            mock_response(mocker, 400, {"message": "lat=40.958 lon=14.54 over the sea"}),
        ],
    )
    caplog.set_level(logging.DEBUG, logger="external.pvgis_client")

    with pytest.raises(ExternalServiceError):
        call_pvgis()
    with pytest.raises(InvalidDataError):
        call_pvgis()

    assert caplog.records
    assert "40.958" not in caplog.text
    assert "14.54" not in caplog.text


def test_whole_call_is_limited_to_20_seconds():
    assert TOTAL_TIMEOUT_SECONDS == 20
    assert TOTAL_TIMEOUT_SECONDS < 30  # RNF_PE_1: every response within 30 s


def test_call_slower_than_the_total_deadline_raises_external_service_error(mocker):
    def slow_pvgis(*args, **kwargs):
        time.sleep(0.5)  # each step within its own timeout, the whole call too slow
        return mock_response(mocker, 200, {"outputs": {"totals": {"fixed": {"E_y": 1.0}}}})

    mocker.patch("external.pvgis_client.requests.get", side_effect=slow_pvgis)
    mocker.patch("external.pvgis_client.TOTAL_TIMEOUT_SECONDS", 0.05)

    started = time.monotonic()
    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert time.monotonic() - started < 0.4
    assert_pvgis_unavailable(error.value)


def stuck_then_fast(mocker, release):
    """requests.get stand-in: the first call hangs (like a DNS stall) until `release` is set."""
    body = {"outputs": {"totals": {"fixed": {"E_y": 1393.19}}}}
    calls = []

    def get(*args, **kwargs):
        calls.append(args)
        if len(calls) == 1:
            release.wait(5)
        return mock_response(mocker, 200, body)

    return get, calls


def test_stuck_call_does_not_delay_the_next_one(mocker):
    release = threading.Event()
    get, calls = stuck_then_fast(mocker, release)
    mocker.patch("external.pvgis_client.requests.get", side_effect=get)
    mocker.patch("external.pvgis_client.TOTAL_TIMEOUT_SECONDS", 1.0)
    try:
        with pytest.raises(ExternalServiceError):
            call_pvgis()

        started = time.monotonic()
        assert call_pvgis() == 1393.19
        assert time.monotonic() - started < 0.5
        assert len(calls) == 2
    finally:
        release.set()


def test_new_call_fails_at_once_when_all_slots_are_stuck(mocker):
    release = threading.Event()
    get, calls = stuck_then_fast(mocker, release)
    mocker.patch("external.pvgis_client.requests.get", side_effect=get)
    mocker.patch("external.pvgis_client.TOTAL_TIMEOUT_SECONDS", 1.0)
    mocker.patch("external.pvgis_client.MAX_CALLS_IN_FLIGHT", 1)
    slots = threading.BoundedSemaphore(1)
    mocker.patch("external.pvgis_client._calls_in_flight", slots)
    try:
        with pytest.raises(ExternalServiceError):
            call_pvgis()

        started = time.monotonic()
        with pytest.raises(ExternalServiceError) as error:
            call_pvgis()
        assert time.monotonic() - started < 0.5
        assert_pvgis_unavailable(error.value)
        assert len(calls) == 1
    finally:
        release.set()

    assert slots.acquire(timeout=2), "the stuck call should give its slot back when it ends"
    slots.release()
    assert call_pvgis() == 1393.19


def trickling_response(mocker, stop):
    """Streamed response that sends one byte every 50 ms, each read within its own timeout."""
    response = mocker.Mock(status_code=200)

    def chunks(chunk_size):
        while not stop.is_set():
            time.sleep(0.05)
            yield b" "

    response.iter_content.side_effect = chunks
    return response


def test_trickling_download_is_closed_at_the_deadline_and_frees_its_slot(mocker):
    stop = threading.Event()
    response = trickling_response(mocker, stop)
    mocker.patch("external.pvgis_client.requests.get", return_value=response)
    mocker.patch("external.pvgis_client.TOTAL_TIMEOUT_SECONDS", 0.3)
    slots = threading.BoundedSemaphore(1)
    mocker.patch("external.pvgis_client._calls_in_flight", slots)
    try:
        with pytest.raises(ExternalServiceError) as error:
            call_pvgis()
        assert_pvgis_unavailable(error.value)

        # The thread stops reading soon after the deadline, closes the download and gives
        # its slot back, although the server would go on sending bytes.
        assert slots.acquire(timeout=1), "the trickling call should give its slot back"
        slots.release()
        response.close.assert_called_once()
    finally:
        stop.set()


def test_body_larger_than_the_limit_raises_external_service_error(mocker):
    response = mocker.Mock(status_code=200)
    response.iter_content.return_value = [b"x" * 600, b"x" * 600]
    mocker.patch("external.pvgis_client.requests.get", return_value=response)
    mocker.patch("external.pvgis_client.MAX_RESPONSE_BYTES", 1000)

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)
    response.close.assert_called_once()


def test_download_is_closed_after_a_normal_answer(mocker):
    body = {"outputs": {"totals": {"fixed": {"E_y": 1393.19}}}}
    response = mock_response(mocker, 200, body)
    mocker.patch("external.pvgis_client.requests.get", return_value=response)

    assert call_pvgis() == 1393.19
    response.close.assert_called_once()


def test_thread_that_cannot_start_gives_its_slot_back(mocker):
    slots = threading.BoundedSemaphore(1)
    mocker.patch("external.pvgis_client._calls_in_flight", slots)
    mocker.patch(
        "external.pvgis_client.threading.Thread.start",
        side_effect=RuntimeError("can't start new thread"),
    )

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)
    assert slots.acquire(blocking=False), "the slot should be free again"


def test_errors_do_not_carry_the_url_of_the_failed_request(mocker):
    url = "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc?lat=40.958&lon=14.54"
    mocker.patch(
        "external.pvgis_client.requests.get",
        side_effect=requests.ConnectionError(f"Max retries exceeded with url: {url}"),
    )

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    # What a logged traceback would show of the exceptions (not of the source lines).
    shown = traceback.TracebackException.from_exception(error.value)
    assert shown.__cause__ is None
    assert shown.__context__ is None or shown.__suppress_context__
    printed = "".join(shown.format_exception_only())
    assert "40.958" not in printed
    assert "14.54" not in printed


@pytest.mark.parametrize(
    "failure",
    [ValueError("bad"), OSError("socket"), UnicodeError("idna")],
    ids=["value-error", "os-error", "unicode-error"],
)
def test_unexpected_failure_of_the_call_raises_external_service_error(mocker, failure):
    mocker.patch("external.pvgis_client.requests.get", side_effect=failure)

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)


def test_deeply_nested_body_raises_external_service_error(mocker):
    depth = 100_000
    mocker.patch(
        "external.pvgis_client.requests.get",
        return_value=mock_response(mocker, 200, raw=b"[" * depth + b"]" * depth),
    )

    with pytest.raises(ExternalServiceError) as error:
        call_pvgis()

    assert_pvgis_unavailable(error.value)


@pytest.mark.parametrize(
    ("status_code", "expected"),
    [(400, InvalidDataError), (500, ExternalServiceError), (302, ExternalServiceError)],
)
def test_error_status_is_decided_before_reading_the_body(mocker, status_code, expected):
    response = mocker.Mock(status_code=status_code)
    response.iter_content.side_effect = requests.exceptions.ChunkedEncodingError("broken body")
    mocker.patch("external.pvgis_client.requests.get", return_value=response)

    with pytest.raises(expected):
        call_pvgis()

    response.iter_content.assert_not_called()
    response.close.assert_called_once()

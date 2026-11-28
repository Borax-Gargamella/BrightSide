"""PVGIS client against real local sockets: requests and urllib3 are not mocked.

The timeouts are scaled down (1 s total, 2 s per read) so that the tests stay fast.
"""

import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from errors import ExternalServiceError, InvalidDataError
from external import pvgis_client

TOTAL = 1.0
READ = 2.0


@pytest.fixture
def slots(monkeypatch):
    semaphore = threading.BoundedSemaphore(2)
    monkeypatch.setattr(pvgis_client, "_calls_in_flight", semaphore)
    monkeypatch.setattr(pvgis_client, "MAX_CALLS_IN_FLIGHT", 2)
    monkeypatch.setattr(pvgis_client, "TOTAL_TIMEOUT_SECONDS", TOTAL)
    monkeypatch.setattr(pvgis_client, "READ_TIMEOUT_SECONDS", READ)
    return semaphore


def free_slots(semaphore):
    taken = 0
    while semaphore.acquire(blocking=False):
        taken += 1
    for _ in range(taken):
        semaphore.release()
    return taken


def wait_for_free_slots(semaphore, expected, limit):
    deadline = time.monotonic() + limit
    while free_slots(semaphore) < expected and time.monotonic() < deadline:
        time.sleep(0.05)
    return free_slots(semaphore)


def timed_call():
    started = time.monotonic()
    with pytest.raises(ExternalServiceError):
        pvgis_client.PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, 0.0)
    return time.monotonic() - started


class SilentPvcalc(BaseHTTPRequestHandler):
    """Accepts the request and never answers."""

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        time.sleep(READ + 2)

    def log_message(self, *args):
        pass


class TricklingPvcalc(BaseHTTPRequestHandler):
    """Sends the headers, then one byte every 0.2 s: each read is within its own timeout."""

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        try:
            for _ in range(100):
                self.wfile.write(b" ")
                self.wfile.flush()
                time.sleep(0.2)
        except OSError:
            pass  # the client closed the download

    def log_message(self, *args):
        pass


class RejectingPvcalc(BaseHTTPRequestHandler):
    """Answers HTTP 400 with headers that announce a body, then never sends it."""

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "1000000")
        self.end_headers()
        self.wfile.flush()
        time.sleep(READ + 2)

    def log_message(self, *args):
        pass


@pytest.fixture
def local_pvcalc(monkeypatch):
    servers = []

    def start(handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        url = f"http://127.0.0.1:{server.server_port}/api/v5_3/PVcalc"
        monkeypatch.setattr(pvgis_client, "PVCALC_URL", url)

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_silent_server_answers_at_the_deadline_and_frees_the_slot(slots, local_pvcalc):
    local_pvcalc(SilentPvcalc)

    assert timed_call() < TOTAL + 0.5
    # The thread ends at the read timeout and gives its slot back.
    assert wait_for_free_slots(slots, 2, READ + 2) == 2


def test_trickling_server_is_cut_at_the_deadline_and_frees_the_slot(slots, local_pvcalc):
    local_pvcalc(TricklingPvcalc)

    assert timed_call() < TOTAL + 0.5
    # The thread stops reading soon after the deadline, although bytes keep coming.
    assert wait_for_free_slots(slots, 2, TOTAL + 1) == 2


def test_dns_stall_answers_at_the_deadline_and_refuses_calls_when_slots_are_full(
    slots, monkeypatch
):
    real_getaddrinfo = socket.getaddrinfo

    def stalled_getaddrinfo(*args, **kwargs):
        time.sleep(TOTAL + 1.5)
        return real_getaddrinfo("127.0.0.1", *args[1:], **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", stalled_getaddrinfo)
    monkeypatch.setattr(pvgis_client, "PVCALC_URL", "http://pvgis.invalid/api/v5_3/PVcalc")

    assert timed_call() < TOTAL + 0.5
    assert timed_call() < TOTAL + 0.5
    assert timed_call() < 0.3  # both slots held by stalled lookups: refused at once

    monkeypatch.setattr(socket, "getaddrinfo", real_getaddrinfo)
    assert wait_for_free_slots(slots, 2, TOTAL + READ + 2) == 2


def test_http_400_with_a_stalled_body_is_a_location_error_at_once(slots, local_pvcalc):
    local_pvcalc(RejectingPvcalc)

    started = time.monotonic()
    with pytest.raises(InvalidDataError) as error:
        pvgis_client.PvgisClient().annual_yield_per_kwp(40.958, 14.540, 30.0, 0.0)

    assert time.monotonic() - started < 0.5
    assert error.value.fields == ["latitude", "longitude"]
    assert wait_for_free_slots(slots, 2, 1) == 2

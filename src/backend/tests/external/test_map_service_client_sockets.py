"""Map service client against real local sockets: requests and urllib3 are not mocked.

The limits are scaled down (1 s in total, 2 s per read) so that the tests stay fast.
"""

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from errors import ExternalServiceError
from external import map_service_client

TOTAL = 1.0
READ = 2.0
PROXY_VARIABLES = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy")


@pytest.fixture(autouse=True)
def fast_limits(monkeypatch):
    monkeypatch.setattr(map_service_client, "TOTAL_TIMEOUT_SECONDS", TOTAL)
    monkeypatch.setattr(map_service_client, "TIMEOUT_SECONDS", READ)
    monkeypatch.setattr(map_service_client, "_rate_limiter", map_service_client._RateLimiter(0, 5))
    # Its own worker: a request left hanging by one test cannot delay the next one.
    monkeypatch.setattr(map_service_client, "_worker", map_service_client._Worker())
    # requests honours the proxy variables: the calls must stay on 127.0.0.1.
    for name in PROXY_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NO_PROXY", "*")


@pytest.fixture
def slots(monkeypatch):
    semaphore = threading.BoundedSemaphore(2)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", semaphore)
    monkeypatch.setattr(map_service_client, "MAX_CALLS_IN_FLIGHT", 2)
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


class SilentNominatim(BaseHTTPRequestHandler):
    """Accepts the request and never answers."""

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        time.sleep(READ + 2)

    def log_message(self, *args):
        pass


class TricklingBodyNominatim(BaseHTTPRequestHandler):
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


class TricklingHeadersNominatim(BaseHTTPRequestHandler):
    """Sends the status line and headers one byte every 0.2 s, and never ends them."""

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        try:
            for byte in b"HTTP/1.1 200 OK\r\nX-Slow: " + b"a" * 100:
                self.wfile.write(bytes([byte]))
                self.wfile.flush()
                time.sleep(0.2)
        except OSError:
            pass

    def log_message(self, *args):
        pass


class FoundNominatim(BaseHTTPRequestHandler):
    """Answers like Nominatim with one match, and records the User-Agent it received."""

    user_agents = []

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        type(self).user_agents.append(self.headers.get("User-Agent"))
        body = json.dumps([{"lat": "40.9584", "lon": "14.5402"}]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class CountingNominatim(BaseHTTPRequestHandler):
    """Answers like Nominatim with one match, and records every request it received."""

    paths = []

    def do_GET(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        type(self).paths.append(self.path)
        body = json.dumps([{"lat": "40.9584", "lon": "14.5402"}]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def local_nominatim(monkeypatch):
    servers = []

    def start(handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        monkeypatch.setattr(
            map_service_client, "SEARCH_URL", f"http://127.0.0.1:{server.server_port}/search"
        )

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def timed_failure():
    started = time.monotonic()
    with pytest.raises(ExternalServiceError):
        map_service_client.MapServiceClient().geocode("Via Roma 10", "Cicciano")
    return time.monotonic() - started


def test_silent_server_answers_at_the_deadline_and_frees_the_slot(slots, local_nominatim):
    local_nominatim(SilentNominatim)

    assert timed_failure() < TOTAL + 0.5
    # The worker ends the request at the read timeout and gives its slot back.
    assert wait_for_free_slots(slots, 2, READ + 2) == 2


def test_trickling_body_is_cut_at_the_deadline_and_frees_the_slot(slots, local_nominatim):
    local_nominatim(TricklingBodyNominatim)

    assert timed_failure() < TOTAL + 0.5
    # The worker stops reading soon after the deadline, although bytes keep coming.
    assert wait_for_free_slots(slots, 2, TOTAL + 1) == 2


def test_trickling_headers_answer_at_the_deadline(slots, local_nominatim):
    local_nominatim(TricklingHeadersNominatim)

    assert timed_failure() < TOTAL + 0.5


def test_trickling_headers_free_the_worker_at_the_deadline(slots, local_nominatim):
    local_nominatim(TricklingHeadersNominatim)  # would keep the headers coming for 20 s

    assert timed_failure() < TOTAL + 0.5
    # The worker drops the connection at the deadline, so the next calls can be sent.
    assert wait_for_free_slots(slots, 2, TOTAL) == 2
    assert timed_failure() < TOTAL + 0.5  # sent and cut again, not stuck in the queue


def test_dns_stall_drops_the_queued_calls_and_sends_nothing_late(slots, monkeypatch):
    monkeypatch.setattr(map_service_client, "MAX_WAIT_SECONDS", 0.5)
    CountingNominatim.paths = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), CountingNominatim)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    release_dns = threading.Event()
    real_getaddrinfo = socket.getaddrinfo
    lookups = []

    def stalled_getaddrinfo(host, port, *args, **kwargs):
        if host != "nominatim.invalid":
            return real_getaddrinfo(host, port, *args, **kwargs)
        lookups.append(host)
        release_dns.wait(10)
        return real_getaddrinfo("127.0.0.1", port, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", stalled_getaddrinfo)
    monkeypatch.setattr(
        map_service_client, "SEARCH_URL", f"http://nominatim.invalid:{server.server_port}/search"
    )
    try:
        # Its request started and hangs in the lookup: the caller stops at the deadline.
        assert timed_failure() < TOTAL + 0.5
        # Queued behind it: refused at the longest wait, its slot kept until the worker drops it.
        assert timed_failure() < 0.5 + 0.5
        assert free_slots(slots) == 0
        assert timed_failure() < 0.3  # every slot taken: refused at once

        release_dns.set()
        assert wait_for_free_slots(slots, 2, READ + 3) == 2
        time.sleep(0.2)
        assert lookups == ["nominatim.invalid"]  # the dropped call never looked up or sent
        # The lookup answered after the deadline: the connection was refused, so not even
        # the stuck request reached the server.
        assert CountingNominatim.paths == []
    finally:
        release_dns.set()
        server.shutdown()
        server.server_close()


def test_real_answer_is_parsed_and_the_user_agent_is_sent(slots, local_nominatim):
    local_nominatim(FoundNominatim)

    result = map_service_client.MapServiceClient("BrightSide-socket-test").geocode(
        "Via Roma 10", "Cicciano"
    )

    assert result == (pytest.approx(40.9584), pytest.approx(14.5402))
    assert FoundNominatim.user_agents == ["BrightSide-socket-test"]
    assert wait_for_free_slots(slots, 2, 1) == 2

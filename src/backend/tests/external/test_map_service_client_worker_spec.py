"""Black-box tests of the map service queue rules, written from the specification.

Oracle: `docs/conventions.md` section 1.2, block "Decided (issue #11), map service":
4 slots taken first and refused at once when full; one worker thread sends every request,
one at a time, in queue order, and starts the next one at least 1 s after the previous one
started and after it ended; a call whose request has not started within the longest wait
fails with `ExternalServiceError` and is never sent later; the caller stops waiting after the
total deadline.

`requests.get` is mocked and the time limits are scaled down, so no test touches the network
and each one runs in about a second at most.
"""

import io
import json
import threading
import time

import pytest

from errors import ExternalServiceError
from external import map_service_client
from external.map_service_client import MapServiceClient, _RateLimiter

MAPS_MESSAGE = "Impossibile connettersi al Servizio Mappe, riprovare più tardi"
SLOTS = 4
"""Calls queued or running at once (conventions 1.2)."""

MATCH = [{"place_id": 7, "lat": "40.9584", "lon": "14.5402", "display_name": "Cicciano"}]
"""A Nominatim `format=json` answer with one match (fictional values)."""

TOLERANCE = 0.03
"""Seconds of timer slack allowed on Windows when checking that two requests are spaced."""


class FakeResponse:
    """Response of `requests.get` that can be read in any of the usual ways."""

    def __init__(self, body=MATCH):
        self.status_code = 200
        self._raw = json.dumps(body).encode()
        self.headers = {"Content-Type": "application/json"}
        self.raw = io.BytesIO(self._raw)
        self.ok = True
        self.is_redirect = False
        self.encoding = "utf-8"

    def iter_content(self, chunk_size=1, decode_unicode=False):
        size = chunk_size or 1
        for start in range(0, len(self._raw), size):
            yield self._raw[start : start + size]

    def close(self):
        return None


class Recorder:
    """Side effect of the mocked `requests.get`: records every request and how many overlap."""

    def __init__(self, duration=0.0, block=None):
        self.lock = threading.Lock()
        self.calls = []  # (q, start, end), in the order the requests were sent
        self.duration = duration
        self.block = block  # function(index) -> Event to wait on, or None
        self.running = 0
        self.most_at_once = 0

    def __call__(self, url, params, **kwargs):
        with self.lock:
            index = len(self.calls)
            self.calls.append([params["q"], time.monotonic(), None])
            self.running += 1
            self.most_at_once = max(self.most_at_once, self.running)
        gate = self.block(index) if self.block else None
        if gate is not None:
            gate.wait(10)
        time.sleep(self.duration)
        with self.lock:
            self.running -= 1
            self.calls[index][2] = time.monotonic()
        return FakeResponse()

    @property
    def queries(self):
        with self.lock:
            return [query for query, _, _ in self.calls]


def configure(monkeypatch, interval, max_wait, total):
    """Scale the limits down."""
    monkeypatch.setattr(map_service_client, "MIN_INTERVAL_SECONDS", interval)
    monkeypatch.setattr(map_service_client, "MAX_WAIT_SECONDS", max_wait)
    monkeypatch.setattr(map_service_client, "TOTAL_TIMEOUT_SECONDS", total)
    limiter = _RateLimiter(interval, max_wait)
    monkeypatch.setattr(map_service_client, "_rate_limiter", limiter)
    return limiter


@pytest.fixture(autouse=True)
def slots(monkeypatch):
    """Every test starts with 4 free slots and its own worker."""
    semaphore = threading.BoundedSemaphore(SLOTS)
    monkeypatch.setattr(map_service_client, "MAX_CALLS_IN_FLIGHT", SLOTS)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", semaphore)
    monkeypatch.setattr(map_service_client, "_worker", map_service_client._Worker())
    return semaphore


def free(semaphore):
    """How many units of the semaphore are free right now (it is left as it was)."""
    taken = 0
    while semaphore.acquire(blocking=False):
        taken += 1
    for _ in range(taken):
        semaphore.release()
    return taken


def wait_until(condition, limit=5.0):
    deadline = time.monotonic() + limit
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


def geocode(address="Via Roma 10"):
    return MapServiceClient(user_agent="BrightSide-spec").geocode(address, "Cicciano")


def in_background(address, outcomes):
    """Start a caller thread; its result or error goes into `outcomes[address]`."""

    def caller():
        try:
            outcomes[address] = geocode(address)
        except Exception as error:  # checked by the test
            outcomes[address] = error

    thread = threading.Thread(target=caller)
    thread.start()
    return thread


def test_spec_fifth_call_is_refused_at_once(mocker, monkeypatch, slots):
    configure(monkeypatch, interval=0.05, max_wait=2.0, total=2.0)
    release = threading.Event()
    recorder = Recorder(block=lambda index: release)
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    outcomes = {}
    threads = [in_background(f"Via {n}", outcomes) for n in range(SLOTS)]
    assert wait_until(lambda: free(slots) == 0)

    started = time.monotonic()
    with pytest.raises(ExternalServiceError) as excinfo:
        geocode("Via Quinta")
    refused_in = time.monotonic() - started

    release.set()
    for thread in threads:
        thread.join(10)
    assert excinfo.value.message == MAPS_MESSAGE
    assert refused_in < 0.2
    assert "Via Quinta, Cicciano" not in recorder.queries
    assert wait_until(lambda: free(slots) == SLOTS)


def test_spec_requests_never_overlap_and_are_spaced_after_start_and_end(mocker, monkeypatch):
    interval = 0.15
    configure(monkeypatch, interval=interval, max_wait=3.0, total=3.0)
    recorder = Recorder(duration=0.1)
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    outcomes = {}
    gate = threading.Barrier(SLOTS)

    def caller(address):
        gate.wait()
        try:
            outcomes[address] = geocode(address)
        except Exception as error:  # checked below
            outcomes[address] = error

    threads = [threading.Thread(target=caller, args=(f"Via {n}",)) for n in range(SLOTS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert all(isinstance(result, tuple) for result in outcomes.values()), outcomes
    assert recorder.most_at_once == 1
    for (_, start, end), (_, next_start, _) in zip(
        recorder.calls, recorder.calls[1:], strict=False
    ):
        assert next_start - start >= interval - TOLERANCE
        assert next_start - end >= interval - TOLERANCE


def test_spec_requests_start_in_queue_order(mocker, monkeypatch, slots):
    configure(monkeypatch, interval=0.02, max_wait=3.0, total=3.0)
    release = threading.Event()
    recorder = Recorder(block=lambda index: release if index == 0 else None)
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    outcomes = {}
    threads = []
    for n, address in enumerate(["Via Uno", "Via Due", "Via Tre", "Via Quattro"]):
        threads.append(in_background(address, outcomes))
        assert wait_until(lambda n=n: free(slots) == SLOTS - n - 1)  # queued before the next

    release.set()
    for thread in threads:
        thread.join(10)

    assert recorder.queries == [
        "Via Uno, Cicciano",
        "Via Due, Cicciano",
        "Via Tre, Cicciano",
        "Via Quattro, Cicciano",
    ]


def test_spec_pause_before_the_request_cannot_let_a_later_call_go_ahead(mocker, monkeypatch):
    interval = 0.1
    configure(monkeypatch, interval=interval, max_wait=3.0, total=3.0)
    recorder = Recorder()
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    real_download = map_service_client._download
    paused = threading.Event()
    pauses = []

    def download_after_a_pause(*args, **kwargs):
        if not pauses:  # the first request is held right before requests.get
            pauses.append(1)
            paused.set()
            time.sleep(3 * interval)
        return real_download(*args, **kwargs)

    monkeypatch.setattr(map_service_client, "_download", download_after_a_pause)
    outcomes = {}
    first = in_background("Via Uno", outcomes)
    assert paused.wait(5)
    second = in_background("Via Due", outcomes)
    first.join(10)
    second.join(10)

    assert recorder.queries == ["Via Uno, Cicciano", "Via Due, Cicciano"]
    (_, first_start, _), (_, second_start, _) = recorder.calls
    assert second_start - first_start >= interval - TOLERANCE


def test_spec_calls_queued_behind_a_stuck_request_fail_and_are_never_sent(
    mocker, monkeypatch, slots
):
    max_wait = 0.3
    configure(monkeypatch, interval=0.02, max_wait=max_wait, total=0.3)
    release = threading.Event()
    recorder = Recorder(block=lambda index: release)  # as in a DNS lookup that hangs
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)

    with pytest.raises(ExternalServiceError):
        geocode("Via Bloccata")  # its request started; its caller stops waiting
    for address in ("Via Due", "Via Tre"):
        started = time.monotonic()
        with pytest.raises(ExternalServiceError) as excinfo:
            geocode(address)
        assert excinfo.value.message == MAPS_MESSAGE
        assert time.monotonic() - started < max_wait + 0.3

    release.set()  # the lookup finally answers
    assert wait_until(lambda: free(slots) == SLOTS)
    time.sleep(0.1)
    assert recorder.queries == ["Via Bloccata, Cicciano"]  # no late burst after the outage


def test_spec_one_worker_thread_sends_every_request(mocker, monkeypatch, slots):
    configure(monkeypatch, interval=0.02, max_wait=0.3, total=0.3)
    release = threading.Event()
    recorder = Recorder(block=lambda index: release)
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    senders = set()
    real_side_effect = recorder.__call__

    def record_sender(*args, **kwargs):
        senders.add(threading.current_thread().ident)
        return real_side_effect(*args, **kwargs)

    mocker.patch("external.map_service_client.requests.get", side_effect=record_sender)
    outcomes = {}
    threads = [in_background(f"Via {n}", outcomes) for n in range(10)]
    for thread in threads:
        thread.join(10)
    release.set()
    assert wait_until(lambda: free(slots) == SLOTS)

    workers = [t for t in threading.enumerate() if t.name == "maps-worker"]
    assert len(senders) == 1
    assert sum(1 for t in workers if t.ident in senders) == 1

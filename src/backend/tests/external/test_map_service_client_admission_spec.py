"""Black-box tests of the map service admission rules, written from the specification.

Oracle: `docs/conventions.md` section 1.2, block "Decided (issue #11), map service":
4 slots taken first and refused at once when full; one caller at a time books its rate slot
and starts its request, so requests start in order and at least one interval apart; past the
longest wait the call fails with `ExternalServiceError`, sends nothing and gives back its slot
and its booking; a total deadline after which the slot is given back and the thread counts
among at most 8 abandoned threads (12 threads in all).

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
"""Calls at once (conventions 1.2)."""
ABANDONED = 8
"""Abandoned threads still running (conventions 1.2): 12 threads in all with the slots."""

MATCH = [{"place_id": 7, "lat": "40.9584", "lon": "14.5402", "display_name": "Cicciano"}]
"""A Nominatim `format=json` answer with one match (fictional values)."""

TOLERANCE = 0.03
"""Seconds of timer slack allowed on Windows when checking that two starts are spaced."""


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

    @property
    def content(self):
        return self._raw

    @property
    def text(self):
        return self._raw.decode()

    def json(self):
        return json.loads(self._raw)

    def raise_for_status(self):
        return None

    def close(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Recorder:
    """Side effect of the mocked `requests.get`: records query and time of every request."""

    def __init__(self, block=None):
        self.lock = threading.Lock()
        self.calls = []  # (q, monotonic time), in the order the requests were sent
        self.block = block  # function(index) -> Event to wait on, or None
        self.events = []

    def __call__(self, *args, **kwargs):
        params = kwargs.get("params")
        if params is None and len(args) > 1:
            params = args[1]
        with self.lock:
            index = len(self.calls)
            self.calls.append((params["q"], time.monotonic()))
        gate = self.block(index) if self.block else None
        if gate is not None:
            gate.wait(10)
        return FakeResponse()

    @property
    def count(self):
        with self.lock:
            return len(self.calls)


def configure(monkeypatch, interval, max_wait, total, admission=None, sleep=time.sleep):
    """Scale the limits down and give the test its own admission state."""
    if admission is None:
        admission = max_wait - 2 * interval
    monkeypatch.setattr(map_service_client, "MIN_INTERVAL_SECONDS", interval)
    monkeypatch.setattr(map_service_client, "MAX_WAIT_SECONDS", max_wait)
    monkeypatch.setattr(map_service_client, "ADMISSION_WAIT_SECONDS", admission)
    monkeypatch.setattr(map_service_client, "TOTAL_TIMEOUT_SECONDS", total)
    limiter = _RateLimiter(interval, max_wait, clock=time.monotonic, sleep=sleep)
    monkeypatch.setattr(map_service_client, "_rate_limiter", limiter)
    return limiter


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    """Every test starts with 4 free slots, 8 free abandoned places and a free turn."""
    slots = threading.BoundedSemaphore(SLOTS)
    places = threading.BoundedSemaphore(ABANDONED)
    monkeypatch.setattr(map_service_client, "MAX_CALLS_IN_FLIGHT", SLOTS)
    monkeypatch.setattr(map_service_client, "MAX_ABANDONED_CALLS", ABANDONED)
    monkeypatch.setattr(map_service_client, "_calls_in_flight", slots)
    monkeypatch.setattr(map_service_client, "_abandoned_calls", places)
    monkeypatch.setattr(map_service_client, "_admission", threading.Lock())
    return slots, places


def free(semaphore):
    """How many units of the semaphore are free right now (it is left as it was)."""
    taken = 0
    while semaphore.acquire(blocking=False):
        taken += 1
    for _ in range(taken):
        semaphore.release()
    return taken


def wait_until(condition, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


def geocode(address="Via Roma 10"):
    return MapServiceClient(user_agent="BrightSide-spec").geocode(address, "Cicciano")


def run_callers(names, outcomes, barrier=None):
    """Start one thread per name that calls `geocode(name)` and stores the outcome."""

    def caller(name):
        if barrier is not None:
            barrier.wait(5)
        try:
            outcomes[name] = geocode(name)
        except Exception as error:  # checked by the test
            outcomes[name] = error

    threads = [threading.Thread(target=caller, args=(name,), name=name) for name in names]
    for thread in threads:
        thread.start()
    return threads


def assert_maps_error(value):
    assert isinstance(value, ExternalServiceError)
    assert value.service == "maps"
    assert value.message == MAPS_MESSAGE


# --- At most 4 calls at once ------------------------------------------------------------


def test_spec_fifth_call_is_refused_at_once_without_booking(mocker, monkeypatch, fresh_state):
    """Conventions 1.2: "a new call first takes one of 4 slots, and fails at once with
    `ExternalServiceError` when they are all taken, before it waits or books anything"."""
    slots, _ = fresh_state
    limiter = configure(monkeypatch, interval=0.3, max_wait=2.0, total=5.0)
    release = threading.Event()
    recorder = Recorder(block=lambda index: release)
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    outcomes = {}
    names = [f"Via {n}" for n in range(1, SLOTS + 1)]
    threads = run_callers(names, outcomes)
    try:
        assert wait_until(lambda: recorder.count == SLOTS)
        spy = mocker.spy(limiter, "wait_for_slot")

        began = time.monotonic()
        with pytest.raises(ExternalServiceError) as excinfo:
            geocode("Via Quinta 5")
        elapsed = time.monotonic() - began

        assert_maps_error(excinfo.value)
        assert elapsed < 0.15  # the next rate slot was 0.3 s away: it did not wait for it
        assert spy.call_count == 0  # nothing booked
        assert recorder.count == SLOTS  # nothing sent
    finally:
        release.set()
        for thread in threads:
            thread.join(10)

    assert all(outcomes[name] == (40.9584, 14.5402) for name in names)
    assert free(slots) == SLOTS  # every slot came back


def test_spec_slots_come_back_so_later_calls_are_admitted(mocker, monkeypatch, fresh_state):
    """A call gives its slot back when it ends: more than 4 calls in a row all succeed."""
    slots, places = fresh_state
    configure(monkeypatch, interval=0.05, max_wait=1.0, total=5.0)
    recorder = Recorder()
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)

    results = [geocode(f"Via {n}") for n in range(SLOTS + 2)]

    assert results == [(40.9584, 14.5402)] * (SLOTS + 2)
    assert recorder.count == SLOTS + 2
    assert wait_until(lambda: free(slots) == SLOTS)
    assert free(places) == ABANDONED  # no call was abandoned


# --- One request per interval, in order -------------------------------------------------


def test_spec_concurrent_requests_start_at_least_one_interval_apart(mocker, monkeypatch):
    """Conventions 1.2: "The requests therefore start in order and at least 1 s apart"."""
    interval = 0.2
    configure(monkeypatch, interval=interval, max_wait=2.0, total=5.0)
    recorder = Recorder()
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    outcomes = {}
    names = [f"Via {n}" for n in range(1, SLOTS + 1)]

    threads = run_callers(names, outcomes, barrier=threading.Barrier(SLOTS))
    for thread in threads:
        thread.join(10)

    assert all(outcomes[name] == (40.9584, 14.5402) for name in names)
    times = [moment for _, moment in recorder.calls]  # in the order they were sent
    assert len(times) == SLOTS
    gaps = [later - earlier for earlier, later in zip(times, times[1:], strict=False)]
    assert all(gap >= interval - TOLERANCE for gap in gaps), gaps


def test_spec_next_caller_cannot_go_ahead_of_one_waiting_for_its_slot(mocker, monkeypatch):
    """Conventions 1.2: "One caller at a time books the next free slot, waits for it and
    starts its request; only then can the next caller book"."""
    interval = 0.2
    b_waiting = threading.Event()
    release_b = threading.Event()

    def sleep(seconds):
        if threading.current_thread().name == "B" and not b_waiting.is_set():
            b_waiting.set()  # B has booked its slot and waits for it
            release_b.wait(5)
        time.sleep(max(seconds, 0))

    configure(monkeypatch, interval=interval, max_wait=3.0, admission=2.4, total=5.0, sleep=sleep)
    recorder = Recorder()
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    outcomes = {}
    threads = []
    try:
        threads += run_callers(["A"], outcomes)
        assert wait_until(lambda: recorder.count == 1)
        threads += run_callers(["B"], outcomes)
        assert b_waiting.wait(3)
        threads += run_callers(["C"], outcomes)
        time.sleep(3 * interval)  # C could go ahead of B meanwhile
        assert recorder.count == 1
    finally:
        release_b.set()
        for thread in threads:
            thread.join(10)

    assert outcomes == {name: (40.9584, 14.5402) for name in "ABC"}
    assert [query for query, _ in recorder.calls] == ["A, Cicciano", "B, Cicciano", "C, Cicciano"]
    times = [moment for _, moment in recorder.calls]
    assert times[1] - times[0] >= interval - TOLERANCE
    assert times[2] - times[1] >= interval - TOLERANCE


# --- Longest wait before the request ----------------------------------------------------


def test_spec_turn_never_comes_fails_within_the_longest_wait(mocker, monkeypatch, fresh_state):
    """Conventions 1.2: "when 5 s in all have passed before the request starts, it fails
    with `ExternalServiceError` without sending anything, and gives back its slot"."""
    slots, _ = fresh_state
    max_wait = 0.6
    configure(monkeypatch, interval=0.1, max_wait=max_wait, total=5.0)
    recorder = Recorder()
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    turn = map_service_client._admission
    turn.acquire()  # another caller holds the turn and never passes it on
    try:
        began = time.monotonic()
        with pytest.raises(ExternalServiceError) as excinfo:
            geocode()
        elapsed = time.monotonic() - began
    finally:
        turn.release()

    assert_maps_error(excinfo.value)
    assert elapsed <= max_wait + 0.15
    assert recorder.count == 0  # nothing sent
    assert wait_until(lambda: free(slots) == SLOTS)  # slot given back
    assert geocode() == (40.9584, 14.5402)  # and the next call is admitted
    assert recorder.count == 1


def test_spec_late_wake_up_fails_sends_nothing_and_gives_back_the_booking(
    mocker, monkeypatch, fresh_state
):
    """Conventions 1.2: a caller whose request has not started when the longest wait has
    passed "fails with `ExternalServiceError` without sending anything, and gives back its
    slot and its rate booking"."""
    slots, _ = fresh_state
    interval = 0.5
    max_wait = 0.6
    a_started = []

    def sleep(seconds):
        time.sleep(max(seconds, 0))
        if threading.current_thread().name == "A":
            # A wakes up late, past the longest wait, before its request can start
            remaining = a_started[0] + max_wait + 0.1 - time.monotonic()
            time.sleep(max(remaining, 0))

    configure(
        monkeypatch, interval=interval, max_wait=max_wait, admission=0.4, total=5.0, sleep=sleep
    )
    recorder = Recorder()
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)

    assert geocode("P") == (40.9584, 14.5402)  # the next rate slot is now 0.5 s away
    outcomes = {}
    a_started.append(time.monotonic())
    (thread,) = run_callers(["A"], outcomes)  # books that slot and waits for it
    thread.join(5)

    assert_maps_error(outcomes["A"])
    assert time.monotonic() - a_started[0] <= max_wait + 0.4
    assert [query for query, _ in recorder.calls] == ["P, Cicciano"]  # A sent nothing
    assert wait_until(lambda: free(slots) == SLOTS)  # slot given back

    # Booking given back: A's slot is in the past, so B starts at once. Had A kept it, the
    # next slot would be one interval after A's, still about 0.4 s away.
    b_called = time.monotonic()
    assert geocode("B") == (40.9584, 14.5402)
    assert [query for query, _ in recorder.calls] == ["P, Cicciano", "B, Cicciano"]
    assert recorder.calls[1][1] - b_called < 0.2


# --- Total deadline and abandoned threads -----------------------------------------------


def test_spec_deadline_fails_and_gives_the_slot_back_at_once(mocker, monkeypatch, fresh_state):
    """Conventions 1.2: the client stops waiting after the total deadline; "At the deadline
    the caller gives its slot back ... and the thread counts among at most 8 abandoned
    threads ... until it ends"."""
    slots, places = fresh_state
    total = 0.4
    configure(monkeypatch, interval=0.05, max_wait=1.0, total=total)
    stuck = threading.Event()
    recorder = Recorder(block=lambda index: stuck if index == 0 else None)
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    try:
        with pytest.raises(ExternalServiceError) as excinfo:
            geocode("Stuck")
        failed = time.monotonic()

        assert_maps_error(excinfo.value)
        assert total - TOLERANCE <= failed - recorder.calls[0][1] <= total + 0.3
        assert free(slots) == SLOTS  # slot back at the deadline, thread still running
        assert free(places) == ABANDONED - 1  # the thread holds one abandoned place
        assert geocode("Next") == (40.9584, 14.5402)  # a stuck lookup blocks nobody
    finally:
        stuck.set()

    assert wait_until(lambda: free(places) == ABANDONED)  # place back when the thread ends
    assert free(slots) == SLOTS


def test_spec_never_more_than_twelve_threads(mocker, monkeypatch, fresh_state):
    """Conventions 1.2: "When 8 are already running, an abandoned call keeps its slot until
    its thread ends: there are never more than 12 threads"."""
    slots, places = fresh_state
    configure(monkeypatch, interval=0.02, max_wait=1.0, total=0.25)
    limit = SLOTS + ABANDONED
    gates = [threading.Event() for _ in range(limit)]
    recorder = Recorder(block=lambda index: gates[index] if index < limit else None)
    mocker.patch("external.map_service_client.requests.get", side_effect=recorder)
    baseline = threading.active_count()
    try:
        outcomes = {}
        for batch in range(limit // SLOTS):  # three rounds of 4 calls that all get stuck
            names = [f"Via {batch}-{n}" for n in range(SLOTS)]
            for thread in run_callers(names, outcomes):
                thread.join(5)
            for name in names:
                assert_maps_error(outcomes[name])
            if batch < ABANDONED // SLOTS:
                assert free(slots) == SLOTS  # abandoned: slots back at the deadline
        assert recorder.count == limit
        assert free(places) == 0  # 8 abandoned threads still running
        assert free(slots) == 0  # the last 4 calls kept their slots
        assert threading.active_count() - baseline <= limit

        began = time.monotonic()
        with pytest.raises(ExternalServiceError) as excinfo:
            geocode("Tredicesima")
        assert_maps_error(excinfo.value)
        assert time.monotonic() - began < 0.1  # refused at once
        assert recorder.count == limit  # no 13th thread sent anything

        gates[limit - SLOTS].set()  # one call that kept its slot ends
        assert wait_until(lambda: free(slots) == 1)
        assert geocode("Dopo") == (40.9584, 14.5402)
        assert recorder.count == limit + 1
    finally:
        for gate in gates:
            gate.set()

    assert wait_until(lambda: free(slots) == SLOTS and free(places) == ABANDONED)

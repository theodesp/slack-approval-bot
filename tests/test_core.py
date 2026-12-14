import threading

import pytest

from slack_approval_gate.core import ApprovalGate
from slack_approval_gate.store import APPROVED, EXPIRED, FAILED, PENDING, REJECTED, Store
from tests.fakes import FakeNotifier


class FakeClock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class Counter:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls = 0
        self._error = error

    def __call__(self) -> None:
        self.calls += 1
        if self._error is not None:
            raise self._error


def make_gate(tmp_path, clock=None, expiry_seconds=60.0, notifier=None):
    clock = clock or FakeClock()
    store = Store(str(tmp_path / "test.db"))
    gate = ApprovalGate(store, notifier or FakeNotifier(), expiry_seconds=expiry_seconds, clock=clock)
    return gate, store, clock


def test_valid_submission_is_pending_and_callback_has_not_run(tmp_path):
    gate, store, _ = make_gate(tmp_path)
    callback = Counter()

    request_id = gate.submit("Send fake invoice", "To: test@example.com", callback)

    assert store.get(request_id).status == PENDING
    assert callback.calls == 0


@pytest.mark.parametrize("title", ["", "   "])
def test_missing_title_is_refused_and_creates_no_request(tmp_path, title):
    gate, store, _ = make_gate(tmp_path)

    with pytest.raises(ValueError):
        gate.submit(title, "details", Counter())

    assert store.list_by_status(PENDING) == []


def test_approved_request_runs_callback_once(tmp_path):
    gate, store, _ = make_gate(tmp_path)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    assert gate.approve(request_id, decided_by="U_FAKE_1")

    assert callback.calls == 1
    assert store.get(request_id).status == APPROVED


def test_rejected_request_never_runs_callback(tmp_path):
    gate, store, _ = make_gate(tmp_path)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    assert gate.reject(request_id, decided_by="U_FAKE_1")

    assert callback.calls == 0
    assert store.get(request_id).status == REJECTED


def test_undecided_request_has_not_run_callback(tmp_path):
    gate, _, _ = make_gate(tmp_path)
    callback = Counter()
    gate.submit("Action", "details", callback)

    assert callback.calls == 0


def test_failed_log_write_prevents_callback(tmp_path, monkeypatch):
    gate, store, _ = make_gate(tmp_path)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    def broken_decide(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(store, "decide", broken_decide)

    with pytest.raises(RuntimeError):
        gate.approve(request_id, decided_by="U_FAKE_1")

    assert callback.calls == 0


def test_second_decision_is_ignored(tmp_path):
    gate, store, _ = make_gate(tmp_path)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    assert gate.approve(request_id, decided_by="U_FAKE_1")
    assert not gate.reject(request_id, decided_by="U_FAKE_2")

    assert callback.calls == 1
    assert store.get(request_id).status == APPROVED


def test_simultaneous_approvals_run_callback_once(tmp_path):
    gate, _, _ = make_gate(tmp_path)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    workers = 8
    barrier = threading.Barrier(workers)

    def approve(index):
        barrier.wait()
        gate.approve(request_id, decided_by=f"U_FAKE_{index}")

    threads = [threading.Thread(target=approve, args=(i,)) for i in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert callback.calls == 1


def test_callback_error_is_recorded_and_not_retried(tmp_path):
    gate, store, _ = make_gate(tmp_path)
    callback = Counter(error=ValueError("fake failure"))
    request_id = gate.submit("Action", "details", callback)

    assert gate.approve(request_id, decided_by="U_FAKE_1")

    saved = store.get(request_id)
    assert saved.status == FAILED
    assert saved.error == "fake failure"
    assert callback.calls == 1


def test_request_expires_and_callback_never_runs(tmp_path):
    clock = FakeClock(now=1000.0)
    notifier = FakeNotifier()
    gate, store, _ = make_gate(tmp_path, clock=clock, expiry_seconds=60.0, notifier=notifier)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    clock.now = 1061.0
    gate.sweep()

    assert store.get(request_id).status == EXPIRED
    assert callback.calls == 0
    assert notifier.updates == [(f"msg-{request_id}", EXPIRED, None)]


def test_approval_after_expiry_is_refused(tmp_path):
    clock = FakeClock(now=1000.0)
    gate, store, _ = make_gate(tmp_path, clock=clock, expiry_seconds=60.0)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    clock.now = 1060.0
    assert not gate.approve(request_id, decided_by="U_FAKE_1")

    assert store.get(request_id).status == EXPIRED
    assert callback.calls == 0


def test_sweep_drops_callbacks_for_expired_requests(tmp_path):
    clock = FakeClock(now=1000.0)
    gate, _, _ = make_gate(tmp_path, clock=clock, expiry_seconds=60.0)
    gate.submit("Action", "details", Counter())

    clock.now = 1061.0
    gate.sweep()

    assert gate._callbacks == {}


def test_pending_request_from_before_restart_cannot_be_approved(tmp_path):
    clock = FakeClock(now=1000.0)
    gate, store, _ = make_gate(tmp_path, clock=clock, expiry_seconds=60.0)
    request_id = gate.submit("Action", "details", Counter())

    restarted = ApprovalGate(store, FakeNotifier(), expiry_seconds=60.0, clock=clock)

    assert not restarted.approve(request_id, decided_by="U_FAKE_1")
    assert store.get(request_id).status == PENDING


def test_submission_posts_request_to_notifier(tmp_path):
    notifier = FakeNotifier()
    gate, _, _ = make_gate(tmp_path, notifier=notifier)

    request_id = gate.submit("Send fake invoice", "details", Counter())

    assert notifier.posted == [(request_id, "Send fake invoice", "details")]


def test_slack_unreachable_leaves_no_pending_request(tmp_path):
    notifier = FakeNotifier(post_error=ConnectionError("fake outage"))
    gate, store, _ = make_gate(tmp_path, notifier=notifier)

    with pytest.raises(ConnectionError):
        gate.submit("Action", "details", Counter())

    assert store.list_by_status(PENDING) == []


def test_decision_updates_the_message_with_the_outcome(tmp_path):
    notifier = FakeNotifier()
    gate, _, _ = make_gate(tmp_path, notifier=notifier)
    request_id = gate.submit("Action", "details", Counter())

    gate.approve(request_id, decided_by="U_FAKE_1")

    assert notifier.updates == [(f"msg-{request_id}", APPROVED, "U_FAKE_1")]


def test_failed_message_update_keeps_the_decision_and_runs_callback(tmp_path):
    notifier = FakeNotifier(update_error=ConnectionError("fake outage"))
    gate, store, _ = make_gate(tmp_path, notifier=notifier)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    assert gate.approve(request_id, decided_by="U_FAKE_1")

    assert callback.calls == 1
    assert store.get(request_id).status == APPROVED


def test_restart_expires_every_pending_request_and_updates_its_message(tmp_path):
    clock = FakeClock(now=1000.0)
    gate, store, _ = make_gate(tmp_path, clock=clock, expiry_seconds=600.0)
    request_id = gate.submit("Action", "details", Counter())

    notifier = FakeNotifier()
    restarted = ApprovalGate(store, notifier, expiry_seconds=600.0, clock=clock)
    restarted.expire_unfinished()

    assert store.get(request_id).status == EXPIRED
    assert notifier.updates == [(f"msg-{request_id}", EXPIRED, None)]


def test_failed_failure_record_keeps_approved_and_shows_failed(tmp_path, monkeypatch):
    notifier = FakeNotifier()
    gate, store, _ = make_gate(tmp_path, notifier=notifier)
    callback = Counter(error=ValueError("fake failure"))
    request_id = gate.submit("Action", "details", callback)

    def broken_set_failed(*args, **kwargs):
        raise RuntimeError("database locked")

    monkeypatch.setattr(store, "set_failed", broken_set_failed)

    assert gate.approve(request_id, decided_by="U_FAKE_1")

    assert callback.calls == 1
    assert store.get(request_id).status == APPROVED
    assert notifier.updates == [(f"msg-{request_id}", FAILED, "U_FAKE_1")]


def test_failed_message_id_save_rolls_back_the_request(tmp_path, monkeypatch):
    gate, store, _ = make_gate(tmp_path)
    callback = Counter()

    def broken_set_message_id(*args, **kwargs):
        raise RuntimeError("database locked")

    monkeypatch.setattr(store, "set_message_id", broken_set_message_id)

    with pytest.raises(RuntimeError):
        gate.submit("Action", "details", callback)

    assert store.list_by_status(PENDING) == []
    assert gate._callbacks == {}
    assert callback.calls == 0


def test_sweep_keeps_running_after_an_error(tmp_path):
    gate, _, _ = make_gate(tmp_path)
    calls = []
    recovered = threading.Event()

    def flaky_sweep():
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionError("fake outage")
        recovered.set()

    gate.sweep = flaky_sweep
    gate.start_background_sweep(interval_seconds=0.01)

    assert recovered.wait(timeout=2)

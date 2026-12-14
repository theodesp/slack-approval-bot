from concurrent.futures import ThreadPoolExecutor

from slack_approval_gate.clicks import CLOSED_TEXT, dispatch_click
from slack_approval_gate.core import ApprovalGate
from slack_approval_gate.store import APPROVED, REJECTED, Store
from tests.fakes import FakeNotifier


class Counter:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> None:
        self.calls += 1


def make_gate(tmp_path, notifier):
    return ApprovalGate(Store(str(tmp_path / "test.db")), notifier, expiry_seconds=60.0)


def click_body(request_id, user_id="U_FAKE_1"):
    return {"actions": [{"value": request_id}], "user": {"id": user_id}}


def test_approve_click_runs_callback_and_records_decider(tmp_path):
    notifier = FakeNotifier()
    gate = make_gate(tmp_path, notifier)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = dispatch_click(gate, notifier, executor, click_body(request_id), approve=True)
        assert future.result() is True

    assert callback.calls == 1
    assert gate._store.get(request_id).status == APPROVED
    assert gate._store.get(request_id).decided_by == "U_FAKE_1"


def test_reject_click_never_runs_callback(tmp_path):
    notifier = FakeNotifier()
    gate = make_gate(tmp_path, notifier)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = dispatch_click(gate, notifier, executor, click_body(request_id), approve=False)
        assert future.result() is True

    assert callback.calls == 0
    assert gate._store.get(request_id).status == REJECTED


def test_late_click_on_closed_request_gets_private_note(tmp_path):
    notifier = FakeNotifier()
    gate = make_gate(tmp_path, notifier)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)
    gate.approve(request_id, decided_by="U_FAKE_1")

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = dispatch_click(gate, notifier, executor, click_body(request_id, "U_FAKE_2"), approve=False)
        assert future.result() is False

    assert callback.calls == 1
    assert notifier.notices == [("U_FAKE_2", CLOSED_TEXT)]


def test_failed_decision_tells_the_clicker_it_was_not_recorded(tmp_path, monkeypatch):
    notifier = FakeNotifier()
    gate = make_gate(tmp_path, notifier)
    callback = Counter()
    request_id = gate.submit("Action", "details", callback)

    def broken_decide(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(gate._store, "decide", broken_decide)

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = dispatch_click(gate, notifier, executor, click_body(request_id), approve=True)
        assert future.result() is False

    assert callback.calls == 0
    assert notifier.notices[0][0] == "U_FAKE_1"
    assert "not recorded" in notifier.notices[0][1]


def test_failed_private_note_is_logged_and_does_not_raise(tmp_path, caplog):
    notifier = FakeNotifier(notify_error=ConnectionError("fake outage"))
    gate = make_gate(tmp_path, notifier)
    request_id = gate.submit("Action", "details", Counter())
    gate.approve(request_id, decided_by="U_FAKE_1")

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = dispatch_click(gate, notifier, executor, click_body(request_id, "U_FAKE_2"), approve=True)
        assert future.result() is False

    assert "could not send a private note" in caplog.text

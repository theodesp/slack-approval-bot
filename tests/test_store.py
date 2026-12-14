import threading

from slack_approval_gate.store import APPROVED, EXPIRED, PENDING, REJECTED, Store


def make_store(tmp_path):
    return Store(str(tmp_path / "test.db"))


def test_every_request_is_logged(tmp_path):
    store = make_store(tmp_path)

    request_id = store.create("Send fake invoice", "To: test@example.com", created_at=100.0, expires_at=200.0)

    saved = store.get(request_id)
    assert saved is not None
    assert saved.title == "Send fake invoice"
    assert saved.details == "To: test@example.com"
    assert saved.status == PENDING
    assert saved.created_at == 100.0


def test_past_decisions_can_be_read(tmp_path):
    store = make_store(tmp_path)
    approved_id = store.create("Action A", "details", created_at=100.0, expires_at=200.0)
    pending_id = store.create("Action B", "details", created_at=101.0, expires_at=200.0)

    assert store.decide(approved_id, APPROVED, decided_by="U_FAKE_1", decided_at=150.0)

    saved = store.get(approved_id)
    assert saved.status == APPROVED
    assert saved.decided_by == "U_FAKE_1"
    assert saved.decided_at == 150.0
    assert [r.id for r in store.list_by_status(PENDING)] == [pending_id]
    assert [r.id for r in store.list_by_status(APPROVED)] == [approved_id]


def test_get_unknown_id_returns_none(tmp_path):
    assert make_store(tmp_path).get("does-not-exist") is None


def test_decide_only_moves_pending_requests(tmp_path):
    store = make_store(tmp_path)
    request_id = store.create("Action", "details", created_at=100.0, expires_at=200.0)

    assert store.decide(request_id, APPROVED, decided_by="U_FAKE_1", decided_at=150.0)
    assert not store.decide(request_id, REJECTED, decided_by="U_FAKE_2", decided_at=151.0)

    saved = store.get(request_id)
    assert saved.status == APPROVED
    assert saved.decided_by == "U_FAKE_1"


def test_decision_at_or_after_expiry_is_refused(tmp_path):
    store = make_store(tmp_path)
    request_id = store.create("Action", "details", created_at=100.0, expires_at=200.0)

    assert not store.decide(request_id, APPROVED, decided_by="U_FAKE_1", decided_at=200.0)
    assert store.get(request_id).status == PENDING


def test_concurrent_decisions_only_one_wins(tmp_path):
    store = make_store(tmp_path)
    request_id = store.create("Action", "details", created_at=100.0, expires_at=200.0)

    workers = 8
    barrier = threading.Barrier(workers)
    results = []
    lock = threading.Lock()

    def decide(index):
        barrier.wait()
        won = store.decide(request_id, APPROVED, decided_by=f"U_FAKE_{index}", decided_at=150.0)
        with lock:
            results.append(won)

    threads = [threading.Thread(target=decide, args=(i,)) for i in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results.count(True) == 1
    assert store.get(request_id).status == APPROVED


def test_pending_request_past_expiry_is_expired_after_restart(tmp_path):
    db_path = str(tmp_path / "test.db")
    first_run = Store(db_path)
    request_id = first_run.create("Old action", "details", created_at=100.0, expires_at=200.0)

    restarted = Store(db_path)
    expired = restarted.expire_overdue(now=300.0)

    assert expired == [(request_id, None)]
    saved = restarted.get(request_id)
    assert saved.status == EXPIRED
    assert saved.decided_by is None


def test_expire_overdue_leaves_requests_still_in_time(tmp_path):
    store = make_store(tmp_path)
    request_id = store.create("Fresh action", "details", created_at=100.0, expires_at=500.0)

    assert store.expire_overdue(now=300.0) == []
    assert store.get(request_id).status == PENDING


def test_expire_all_pending_returns_message_ids(tmp_path):
    store = make_store(tmp_path)
    request_id = store.create("Action", "details", created_at=100.0, expires_at=500.0)
    store.set_message_id(request_id, "1700000000.000001")

    assert store.expire_all_pending(now=300.0) == [(request_id, "1700000000.000001")]
    assert store.get(request_id).status == EXPIRED

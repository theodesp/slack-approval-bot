import logging
import threading
import time
from collections.abc import Callable

from slack_approval_gate.notifier import Notifier
from slack_approval_gate.store import APPROVED, EXPIRED, FAILED, REJECTED, Store

logger = logging.getLogger(__name__)


class ApprovalGate:
    def __init__(
        self,
        store: Store,
        notifier: Notifier,
        expiry_seconds: float,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._store = store
        self._notifier = notifier
        self._expiry_seconds = expiry_seconds
        self._clock = clock
        self._callbacks: dict[str, Callable[[], None]] = {}
        self._lock = threading.Lock()

    def submit(self, title: str, details: str, callback: Callable[[], None]) -> str:
        title = title.strip()
        if not title:
            raise ValueError("title must not be empty")
        now = self._clock()
        request_id = self._store.create(
            title, details, created_at=now, expires_at=now + self._expiry_seconds
        )
        with self._lock:
            self._callbacks[request_id] = callback
        try:
            message_id = self._notifier.post_request(request_id, title, details)
            self._store.set_message_id(request_id, message_id)
        except Exception:
            with self._lock:
                self._callbacks.pop(request_id, None)
            self._store.delete(request_id)
            raise
        return request_id

    def approve(self, request_id: str, decided_by: str) -> bool:
        return self._decide(request_id, APPROVED, decided_by)

    def reject(self, request_id: str, decided_by: str) -> bool:
        return self._decide(request_id, REJECTED, decided_by)

    def sweep(self) -> None:
        self._expire(self._store.expire_overdue(self._clock()))

    def expire_unfinished(self) -> None:
        self._expire(self._store.expire_all_pending(self._clock()))

    def start_background_sweep(self, interval_seconds: float) -> threading.Thread:
        def loop() -> None:
            while True:
                time.sleep(interval_seconds)
                try:
                    self.sweep()
                except Exception:
                    logger.exception("expiry sweep failed; will retry")

        thread = threading.Thread(target=loop, daemon=True)
        thread.start()
        return thread

    def _expire(self, expired: list[tuple[str, str | None]]) -> None:
        for request_id, message_id in expired:
            with self._lock:
                self._callbacks.pop(request_id, None)
            self._update_message(message_id, EXPIRED, None)

    def _decide(self, request_id: str, status: str, decided_by: str) -> bool:
        now = self._clock()
        self._expire(self._store.expire_overdue(now))
        with self._lock:
            callback = self._callbacks.get(request_id)
        if callback is None:
            return False
        message_id = self._store.get(request_id).message_id
        if not self._store.decide(request_id, status, decided_by, now):
            return False
        with self._lock:
            self._callbacks.pop(request_id, None)
        final_status = status
        if status == APPROVED and not self._run(request_id, callback):
            final_status = FAILED
        self._update_message(message_id, final_status, decided_by)
        return True

    def _run(self, request_id: str, callback: Callable[[], None]) -> bool:
        try:
            callback()
        except Exception as error:
            try:
                self._store.set_failed(request_id, str(error) or type(error).__name__)
            except Exception:
                logger.exception("could not record the failure of request %s", request_id)
            return False
        return True

    def _update_message(self, message_id: str | None, status: str, decided_by: str | None) -> None:
        if message_id is None:
            return
        try:
            self._notifier.update_request(message_id, status, decided_by)
        except Exception:
            logger.exception("could not update Slack message %s", message_id)

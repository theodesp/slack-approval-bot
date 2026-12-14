import logging
from concurrent.futures import Executor, Future
from typing import Any

from slack_approval_gate.core import ApprovalGate
from slack_approval_gate.notifier import Notifier

logger = logging.getLogger(__name__)

CLOSED_TEXT = "This request is already closed."
NOT_RECORDED_TEXT = "Your decision was not recorded. Please try again."


def dispatch_click(
    gate: ApprovalGate,
    notifier: Notifier,
    executor: Executor,
    body: dict[str, Any],
    approve: bool,
) -> Future:
    request_id = body["actions"][0]["value"]
    user_id = body["user"]["id"]

    def decide() -> bool:
        try:
            if approve:
                accepted = gate.approve(request_id, decided_by=user_id)
            else:
                accepted = gate.reject(request_id, decided_by=user_id)
        except Exception:
            logger.exception("approval decision failed for request %s", request_id)
            _notify(notifier, user_id, NOT_RECORDED_TEXT)
            return False
        if not accepted:
            _notify(notifier, user_id, CLOSED_TEXT)
        return accepted

    return executor.submit(decide)


def _notify(notifier: Notifier, user_id: str, text: str) -> None:
    try:
        notifier.notify_user(user_id, text)
    except Exception:
        logger.exception("could not send a private note to %s", user_id)

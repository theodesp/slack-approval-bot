from typing import Any, Protocol

from slack_approval_gate.store import APPROVED, EXPIRED, FAILED, REJECTED

APPROVE_ACTION = "approval_approve"
REJECT_ACTION = "approval_reject"

SECTION_TEXT_LIMIT = 2900


class Notifier(Protocol):
    def post_request(self, request_id: str, title: str, details: str) -> str: ...

    def update_request(self, message_id: str, status: str, decided_by: str | None) -> None: ...

    def notify_user(self, user_id: str, text: str) -> None: ...


class SlackNotifier:
    def __init__(self, client: Any, channel: str) -> None:
        self._client = client
        self._channel = channel

    def post_request(self, request_id: str, title: str, details: str) -> str:
        response = self._client.chat_postMessage(
            channel=self._channel,
            text=f"Approval needed: {_escape(title)}",
            blocks=[
                _section(_clip(f"*Approval needed: {_escape(title)}*\n{_escape(details)}")),
                {
                    "type": "actions",
                    "elements": [
                        _button("Approve", APPROVE_ACTION, "primary", request_id),
                        _button("Reject", REJECT_ACTION, "danger", request_id),
                    ],
                },
            ],
        )
        return response["ts"]

    def update_request(self, message_id: str, status: str, decided_by: str | None) -> None:
        text = _outcome_text(status, decided_by)
        self._client.chat_update(
            channel=self._channel,
            ts=message_id,
            text=text,
            blocks=[_section(text)],
        )

    def notify_user(self, user_id: str, text: str) -> None:
        self._client.chat_postEphemeral(channel=self._channel, user=user_id, text=text)


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _clip(text: str) -> str:
    if len(text) <= SECTION_TEXT_LIMIT:
        return text
    cut = text[: SECTION_TEXT_LIMIT - 1]
    amp = cut.rfind("&")
    if amp != -1 and ";" not in cut[amp:]:
        cut = cut[:amp]
    return cut + "…"


def _section(text: str) -> dict[str, Any]:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _button(label: str, action_id: str, style: str, value: str) -> dict[str, Any]:
    return {
        "type": "button",
        "action_id": action_id,
        "style": style,
        "text": {"type": "plain_text", "text": label},
        "value": value,
    }


def _outcome_text(status: str, decided_by: str | None) -> str:
    if status == APPROVED:
        return f"Approved by <@{decided_by}>"
    if status == REJECTED:
        return f"Rejected by <@{decided_by}>"
    if status == FAILED:
        return f"Approved by <@{decided_by}>, but the action failed"
    if status == EXPIRED:
        return "Expired with no decision"
    raise ValueError(f"unexpected status: {status}")

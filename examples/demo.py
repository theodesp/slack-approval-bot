import tempfile
from pathlib import Path

from slack_approval_gate.core import ApprovalGate
from slack_approval_gate.store import Store


class PrintNotifier:
    def post_request(self, request_id, title, details):
        print(f"posted: {title} ({details})")
        return f"msg-{request_id}"

    def update_request(self, message_id, status, decided_by):
        print(f"message updated: {status} by {decided_by}")

    def notify_user(self, user_id, text):
        print(f"private note to {user_id}: {text}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(str(Path(tmp) / "demo.db"))
        gate = ApprovalGate(store, PrintNotifier(), expiry_seconds=60)

        request_id = gate.submit(
            "Send fake invoice",
            "To: test@example.com",
            callback=lambda: print("callback ran: invoice sent"),
        )
        gate.approve(request_id, decided_by="U_FAKE_DEMO")

        print(f"final status: {store.get(request_id).status}")


if __name__ == "__main__":
    main()

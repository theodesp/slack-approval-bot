import os
from concurrent.futures import ThreadPoolExecutor

from slack_approval_gate.clicks import dispatch_click
from slack_approval_gate.config import load_config
from slack_approval_gate.core import ApprovalGate
from slack_approval_gate.notifier import APPROVE_ACTION, REJECT_ACTION, SlackNotifier
from slack_approval_gate.store import Store

SWEEP_INTERVAL_SECONDS = 30
WORKER_THREADS = 4


def main() -> None:
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler

    config = load_config(os.environ)
    app = App(token=config.bot_token)
    notifier = SlackNotifier(app.client, config.channel)
    gate = ApprovalGate(Store(config.db_path), notifier, expiry_seconds=config.expiry_seconds)
    gate.expire_unfinished()
    gate.start_background_sweep(SWEEP_INTERVAL_SECONDS)
    executor = ThreadPoolExecutor(max_workers=WORKER_THREADS)

    @app.action(APPROVE_ACTION)
    def on_approve(ack, body):
        ack()
        dispatch_click(gate, notifier, executor, body, approve=True)

    @app.action(REJECT_ACTION)
    def on_reject(ack, body):
        ack()
        dispatch_click(gate, notifier, executor, body, approve=False)

    SocketModeHandler(app, config.app_token).start()


if __name__ == "__main__":
    main()

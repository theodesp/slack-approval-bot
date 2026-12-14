# Slack Approval Gate

A small Python library that makes an AI agent wait for a person before it acts. The agent posts a request to Slack with Approve and Reject buttons. The action runs only if someone clicks Approve.

The rule is enforced in code. The action's callback is only called from the approve path, so a prompt cannot skip the check.

## What it does

- Your agent submits a title, details and a callback.
- The request appears in a Slack channel with two buttons.
- Approve runs the callback once. Reject never runs it.
- If nobody decides before the expiry time, the request counts as rejected.
- Every request and decision is saved to a local SQLite file, with who decided and when.

## Local development

Requires Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Run the demo. It uses a fake notifier, so it needs no Slack tokens:

```bash
python examples/demo.py
```

## Slack app setup

1. Create a Slack app at api.slack.com/apps.
2. Turn on Socket Mode. Create an app-level token with the `connections:write` scope.
3. Turn on Interactivity.
4. Add the bot scope `chat:write`, then install the app to your workspace.
5. Invite the bot to the channel where approvals should appear.

## Configuration

The app reads these environment variables. Copy `.env.example` to `.env` and fill in your own values. Never commit `.env`.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `SLACK_BOT_TOKEN` | yes | | Bot token, starts with `xoxb-` |
| `SLACK_APP_TOKEN` | yes | | App-level token, starts with `xapp-` |
| `SLACK_APPROVAL_CHANNEL` | yes | | Channel ID where requests are posted |
| `APPROVAL_EXPIRY_SECONDS` | no | `3600` | Seconds before an unanswered request expires |
| `APPROVAL_DB_PATH` | no | `./approvals.db` | SQLite file for the decision log |

The app does not read `.env` by itself. Load it in your shell first:

```bash
set -a; source .env; set +a
python -m slack_approval_gate.app
```

## Example

```python
from slack_approval_gate.core import ApprovalGate
from slack_approval_gate.notifier import SlackNotifier
from slack_approval_gate.store import Store

gate = ApprovalGate(Store("./approvals.db"), notifier, expiry_seconds=600)

gate.submit(
    "Send weekly report",
    "To: finance@example.com",
    callback=send_report,
)
```

`notifier` is a `SlackNotifier` built from your Slack client. See `examples/demo.py` for a version that needs no Slack.

## Limits

- **Pending requests expire on restart.** Callbacks live in memory, so the app cannot run them after a restart. Every request still pending at startup is marked expired, and its Slack message is updated to say so.
- **The Slack channel is the access control.** Anyone who can click a button in that channel can approve. Use a private channel with only the people who should approve.
- **Run one bot process only.** Slack sends each click to one random Socket Mode connection. Two bot processes would split the clicks between them, and each one would only know about its own requests.
- **Callbacks run in the same process.** A slow callback holds one of the worker threads. Start long jobs in their own background task.
- **The library cannot stop code that calls the callback directly.** The guarantee is that the library never runs the callback without an approval.

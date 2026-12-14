# Design

## Context

New project with no existing code. See proposal.md for the motivation. The main constraint is that the approval rule must hold even if the calling agent behaves badly, so it is enforced in the library and not in prompts.

A callback is a Python function in the same process as the library. After a restart, a stored request cannot get its callback back, because functions are not saved in the database.

## Goals / Non-Goals

**Goals:**
- A small library with a clear public surface: submit a request, read a request, list requests.
- Exactly-once callback execution, even with double clicks.
- Easy to test without Slack, using a fake Slack client.

**Non-Goals:**
- Running callbacks in a separate process or sandbox.
- Resuming a pending request after a restart (see Decisions).
- Multiple approvers, roles, or other chat platforms.

## Decisions

**1. Callbacks live in memory. The database stores only data.**
A registry in the running process maps request IDs to callbacks. Only the title, details, status and timestamps go into SQLite.
Alternative: store a callback name and look it up after restart. This allows resuming, but adds a naming and versioning problem for a first version. Rejected for now.
Consequence: a request pending at restart is marked expired and never runs. This matches the "expired counts as rejected" rule and is safe by default.

**2. One state machine, one place that runs callbacks.**
Statuses: `pending`, `approved`, `rejected`, `expired`, `failed`. Transitions only go out of `pending`, except `approved` to `failed`. A single function performs approval and is the only code that calls a callback. Tests check that no other path reaches it.

**3. An atomic database update gives exactly-once.**
Approval is `UPDATE requests SET status='approved', decided_by=?, decided_at=? WHERE id=? AND status='pending'`. The callback runs only if exactly one row changed. Two simultaneous clicks cannot both win.
Alternative: an in-process lock. It breaks if the process is ever run twice. The database check is simpler and safer.

**4. Log first, then run.**
The approval row is committed before the callback is called. If the commit fails, the callback does not run. The result of the callback (`failed` plus the error text) is written afterwards.

**5. Expiry is checked on every decision and by a background timer.**
On a decision, the system compares the current time with the expiry time and refuses late approvals, so correctness never depends on the timer. A timer thread also sweeps pending requests so that Slack messages are updated. At startup, every request still pending is expired, and its Slack message is updated using the message ID saved in the log.

**6. Slack access sits behind a thin interface.**
The core talks to a small `Notifier` interface (post message, update message). The Slack Bolt version implements it in Socket Mode, so no public URL is needed. Tests use a fake notifier. This also keeps other chat platforms possible later without changing the core.

**7. Callbacks run in a worker thread, not in the Slack handler.**
Slack expects button clicks to be acknowledged within 3 seconds. The handler acknowledges the click, records the decision, then hands the callback to a thread pool.

**8. Configuration from environment variables.**
`SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, `SLACK_APPROVAL_CHANNEL`, `APPROVAL_EXPIRY_SECONDS`, `APPROVAL_DB_PATH`. A `.env.example` lists them with fake values. Startup fails with a clear message that names a missing variable and never prints values.

**9. Layout.**
A `src/` package with modules for core (state machine and store), notifier (interface and Slack implementation), and config. Tests in `tests/`. Python 3.11 or newer, `pytest` for tests, standard library `sqlite3` for storage.

## Risks / Trade-offs

- [Any Slack channel member can click Approve] → Out of scope here. Document that the channel is the access control, and note allowed-approver lists as a follow-up change.
- [Callback runs in the same process as the bot, so a hung callback ties up a worker] → Use a small thread pool and record failures. Document that long jobs should start a background task and return quickly.
- [Pending requests are lost on restart] → They become expired, which is the safe result. Document it clearly in the README.
- [SQLite with several processes writing] → The conditional UPDATE keeps decisions correct. Running one bot process is the supported setup for now.
- [A malicious or buggy agent calls the callback directly] → The library cannot stop code in the same process from calling its own function. The guarantee is that the library never runs the callback without approval. State this honestly in the README.

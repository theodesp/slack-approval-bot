# Tasks

## 1. Project setup

- [x] 1.1 Create the Python package layout (`src/` package with core, notifier and config modules, plus `tests/`) with `pyproject.toml` for Python 3.11+, and verify `python3.13 -m venv .venv` (any Python 3.11+) followed by `.venv/bin/pip install -e .` succeeds
- [x] 1.2 Add dev dependencies (slack-bolt, pytest) to `pyproject.toml` and a `.env.example` with fake values for every variable in design.md. Document the venv activation steps in the README stub, and verify with `.venv/bin/pytest` that it runs and finds zero tests without errors
- [x] 1.3 Add a `.gitignore` covering `.venv/`, `.env` and the SQLite file, and verify `git status` does not list any of them after creating them

## 2. Storage and decision log

- [x] 2.1 Implement the SQLite store: create a request, read by ID, list by status. Verify with tests for the "Every request is logged" and "Past decisions can be read" scenarios
- [x] 2.2 Implement the conditional status update (only from `pending`) that records decider and time. Verify with a test where two updates race and only one succeeds
- [x] 2.3 Mark requests that are pending past their expiry as expired at startup. Verify with the "Restart with an old pending request" scenario test using a temp database file

## 3. Approval core

- [x] 3.1 Implement submit with validation (empty title is refused) and the in-memory callback registry. Verify with the "Valid submission" and "Missing title" scenario tests, including that the callback has not run
- [x] 3.2 Implement approve and reject as the only code path that runs a callback, writing the log before the call. Verify with the approved, rejected and no-decision scenario tests, and a test that a failed log write prevents the callback
- [x] 3.3 Enforce one decision per request. Verify with the "Second click" and "Two approvals at the same time" tests, asserting the callback ran exactly once
- [x] 3.4 Record callback failures as `failed` with the error text and no retry. Verify with the "Callback raises an error" test
- [x] 3.5 Implement expiry: refuse late approvals by comparing times on every decision, and add a background sweep for pending requests. Verify with the "Request expires" and "Approval after expiry" tests using a controllable clock

## 4. Slack interface

- [x] 4.1 Define the `Notifier` interface and a fake implementation for tests, then verify the core tests from group 3 run against the fake with no network
- [x] 4.2 Implement the Slack Bolt notifier in Socket Mode: post a message with title, details, Approve and Reject buttons. Verify with a test against a stubbed Slack client, including the "Slack is unreachable" scenario
- [x] 4.3 Handle button clicks: acknowledge within the Slack time limit, record the decision, run the callback in a worker thread. Verify with approve and reject click tests using fake payloads
- [x] 4.4 Update the message after a decision or expiry (outcome, who decided, buttons removed) and send a private note for late clicks. Verify with the "After a decision", "After expiry" and "Click on a decided request" scenario tests
- [x] 4.5 Load Slack tokens, channel, expiry and database path from environment variables and stop with a clear error for a missing variable without printing values. Verify with the "Missing token" test

## 5. Docs, example and release checks

- [x] 5.1 Write a README covering what it does, setup of the Slack app, the environment variables, a short usage example, and the limits from design.md (restart behavior, channel as access control, same-process callbacks). Verify a new reader can run the example against a fake notifier by following the README as written
- [x] 5.2 Add `examples/demo.py` that submits one fake action using a fake notifier by default. Verify `python examples/demo.py` runs with no tokens and prints the outcome
- [x] 5.3 Add a LICENSE file (MIT) and a GitHub Actions workflow that runs the tests. Verify the workflow file passes a YAML check and the tests pass locally
- [x] 5.4 Scan the repo for secrets and real identifiers (tokens, workspace IDs, channel names). Verify the scan finds nothing outside `.env.example` fake values
- [ ] 5.5 Run the whole suite and one manual end-to-end check in a test Slack workspace with a throwaway channel. Verify approve, reject and expiry each behave as the specs describe

## 6. Hardening (review follow-ups)

- [x] 6.1 Keep a recorded decision when the Slack message update fails: log the error and still run the callback. Verify with the "Update fails after approval" test
- [x] 6.2 Keep the expiry sweep running after an error: log the error and retry on the next tick. Verify with the "sweep keeps running after an error" test
- [x] 6.3 Escape Slack mentions and shorten long text so the message is accepted. Verify with the escaping and long-details tests
- [x] 6.4 Save each Slack message ID with its request, and expire every pending request at startup, updating its message. Verify with the "restart expires every pending request" test and the store's message ID test

- [x] 6.5 Refuse a decision at or after the expiry time, in the same database update that records it. Verify with the "Decision at or after expiry" store test and the "Approval at the expiry time" scenario
- [x] 6.6 Keep an approval when recording its failure also fails: log the error and show "failed" in Slack. Verify with the "failed failure record" core test
- [x] 6.7 Roll back a submission when saving its message ID fails, and log nothing extra on the normal path. Verify with the "failed message ID save" core test
- [x] 6.8 Log errors from private notes instead of raising them, and keep text shortening from splitting an escape code. Verify with the private-note and escape-code tests

## Workflow follow-up

- Archive the change after the end-to-end check passes, so the requirements move into `openspec/specs/`.

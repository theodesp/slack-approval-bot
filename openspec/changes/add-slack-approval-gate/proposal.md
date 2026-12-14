# Proposal

## Why

AI agents often need a person to confirm a step before it runs, such as sending a message or changing a live system. Today each agent project writes its own one-off check, and many only rely on the prompt to stop the agent. A prompt is not a guarantee. We want one small, reusable approval step that any agent can call, where the "nothing runs until approved" rule is enforced in code.

## What Changes

- Add a Python library that lets an agent submit a pending action with a title, details and a callback.
- Add a gate that runs the callback only after a person approves. No other code path can run it.
- Post each pending action to Slack with Approve and Reject buttons.
- Expire pending actions after a set time. An expired action counts as rejected and its callback never runs.
- Save every decision to a local SQLite log with who decided and when.
- Ship with tests that use fake data only, a `.env.example`, and no real tokens or workspace IDs in the repo.

Out of scope for this change:

- Approval chains with more than one approver.
- Role or group rules about who may approve.
- A web dashboard.
- Chat platforms other than Slack.
- Any hosted service. This is a library you run yourself.

## Capabilities

### New Capabilities
- `approval-requests`: submitting a pending action, the code-level gate that runs the callback only after approval, and expiry of unanswered requests.
- `slack-approval-interface`: posting a request to Slack, handling the Approve and Reject button clicks, and updating the message with the outcome.
- `decision-log`: the local SQLite record of every request and decision, including who decided and when.

### Modified Capabilities

None. This is a new project and has no existing specs.

## Impact

- New Python package with Slack Bolt as its main dependency, and SQLite from the standard library.
- Needs a Slack app with a bot token and an app token, supplied through environment variables.
- No effect on other systems. The callback is code the calling agent owns, and the library only decides whether it runs.

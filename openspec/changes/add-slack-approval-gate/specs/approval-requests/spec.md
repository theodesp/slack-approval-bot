# Spec Delta

## Purpose

Lets an agent submit an action that must be approved by a person before it runs, and guarantees in code that the action never runs without that approval.

## ADDED Requirements

### Requirement: Submit a pending action
The system SHALL let a caller submit a pending action made of a title, details and a callback. Submitting SHALL return a request ID and SHALL NOT run the callback.

#### Scenario: Valid submission
- **WHEN** a caller submits an action with a title, details and a callback
- **THEN** the system returns a request ID and the request has the status "pending"
- **AND** the callback has not run

#### Scenario: Missing title
- **WHEN** a caller submits an action with an empty title
- **THEN** the system rejects the submission with an error and creates no request

### Requirement: Callback runs only after approval
The system SHALL run a request's callback only after a person approves that request. No other path SHALL run it.

#### Scenario: Approved request
- **WHEN** a person approves a pending request
- **THEN** the system runs the callback exactly once
- **AND** the request status becomes "approved"

#### Scenario: Rejected request
- **WHEN** a person rejects a pending request
- **THEN** the callback never runs
- **AND** the request status becomes "rejected"

#### Scenario: No decision yet
- **WHEN** a request is still pending
- **THEN** the callback has not run

### Requirement: A request is decided only once
The system SHALL accept only the first decision on a request. Later decisions on the same request SHALL be ignored.

#### Scenario: Second click on an approved request
- **GIVEN** a request that was approved
- **WHEN** a person tries to reject it
- **THEN** the status stays "approved" and the callback is not run a second time

#### Scenario: Two approvals at the same time
- **WHEN** two people approve the same pending request at nearly the same moment
- **THEN** the callback runs exactly once

### Requirement: Unanswered requests expire as rejected
The system SHALL treat a pending request as rejected once its expiry time has passed. The expiry time SHALL be configurable, and the callback SHALL NOT run for an expired request.

#### Scenario: Request expires
- **WHEN** the expiry time passes with no decision
- **THEN** the request status becomes "expired"
- **AND** the callback never runs

#### Scenario: Approval after expiry
- **GIVEN** a request that has expired
- **WHEN** a person tries to approve it
- **THEN** the approval is refused and the callback does not run

#### Scenario: Approval at the expiry time
- **GIVEN** a pending request whose expiry time is exactly now
- **WHEN** a person approves it
- **THEN** the approval is refused, the request becomes "expired", and the callback does not run

### Requirement: Expiry keeps running after errors
The system SHALL keep checking for expired requests even if one check fails.

#### Scenario: One check fails
- **GIVEN** the expiry check raises an error once
- **WHEN** the next check runs
- **THEN** expired requests are still marked "expired" and the error is logged

### Requirement: Callback failures are reported
The system SHALL record a failure if an approved callback raises an error, and SHALL NOT run it again automatically.

#### Scenario: Callback raises an error
- **WHEN** an approved callback raises an error
- **THEN** the request status becomes "failed" and the error message is recorded
- **AND** the callback is not retried

#### Scenario: Recording the failure also fails
- **GIVEN** an approved callback that raises an error, and a database that cannot save the failure
- **WHEN** the approval is handled
- **THEN** the approval is kept, the error is logged, and the Slack message shows the action failed

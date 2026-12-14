# Spec Delta

## Purpose

Keeps a local, permanent record of every approval request and what happened to it, so a person can later see who approved what and when.

## ADDED Requirements

### Requirement: Every request is logged
The system SHALL save each request to a local SQLite database when it is submitted, with its title, details, status and time of submission.

#### Scenario: Request is submitted
- **WHEN** a request is submitted
- **THEN** a log entry exists with the title, the details, the status "pending" and the submission time

### Requirement: Every outcome is logged with who and when
The system SHALL record each outcome with its time. For an approval or a rejection it SHALL also record the Slack user who decided.

#### Scenario: Approval is logged
- **WHEN** a person approves a request
- **THEN** the log shows the status "approved", that person's Slack user ID and the time of the decision

#### Scenario: Expiry is logged
- **WHEN** a request expires
- **THEN** the log shows the status "expired" and the expiry time, with no deciding user

#### Scenario: Callback failure is logged
- **WHEN** an approved callback fails
- **THEN** the log shows the status "failed" and the error message

### Requirement: The log is written before the callback runs
The system SHALL save an approval to the log before it runs the callback, and SHALL NOT run the callback if the save fails.

#### Scenario: Log write fails
- **WHEN** a person approves a request and the log cannot be written
- **THEN** the callback does not run
- **AND** the person is told the approval was not recorded

### Requirement: Past decisions can be read
The system SHALL let a caller read a request and its decision history by request ID, and list requests by status.

#### Scenario: Read by ID
- **WHEN** a caller asks for a request by its ID
- **THEN** the system returns its title, details, status, decider and decision time

#### Scenario: List by status
- **WHEN** a caller lists requests with the status "pending"
- **THEN** the system returns only the pending requests

### Requirement: The log survives restarts
The system SHALL keep the log in a file on disk. Every request that is still pending when the system starts SHALL be marked "expired", and its callback SHALL NOT run.

#### Scenario: Restart with a pending request
- **GIVEN** a pending request whose expiry time has not yet passed when the system stops
- **WHEN** the system starts again
- **THEN** that request is marked "expired" and its callback does not run

#### Scenario: Restart with an old pending request
- **GIVEN** a pending request whose expiry time passed while the system was stopped
- **WHEN** the system starts again
- **THEN** that request is marked "expired" and its callback does not run

### Requirement: Each request keeps its Slack message
The system SHALL save the ID of the Slack message for each request, so that the message can be updated after a restart.

#### Scenario: Message ID is saved
- **WHEN** a request is posted to Slack
- **THEN** the log stores the message ID with the request

#### Scenario: Saving the message ID fails
- **GIVEN** a request that was posted to Slack, and a database that cannot save the message ID
- **WHEN** the submission is handled
- **THEN** the request is removed, its callback is not registered, and the error is raised

#### Scenario: Request expires during a restart
- **GIVEN** a pending request whose Slack message ID is saved
- **WHEN** the system starts again
- **THEN** the Slack message is updated to show that the request expired

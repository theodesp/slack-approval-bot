# Spec Delta

## Purpose

Shows pending requests to people in Slack and turns their Approve and Reject button clicks into decisions on those requests.

## ADDED Requirements

### Requirement: Post a request to Slack
The system SHALL post each new request to a configured Slack channel as a message that shows the title and details and has an Approve button and a Reject button.

#### Scenario: New request is posted
- **WHEN** a request is submitted
- **THEN** a message with the title, the details, an Approve button and a Reject button appears in the configured channel

#### Scenario: Slack is unreachable
- **WHEN** the system cannot post the message to Slack
- **THEN** the submission returns an error and the request is not left pending without a message

### Requirement: Buttons record a decision
The system SHALL treat a click on Approve as an approval and a click on Reject as a rejection of the request that the message belongs to.

#### Scenario: Approve click
- **WHEN** a person clicks Approve on a pending request's message
- **THEN** the request is approved

#### Scenario: Reject click
- **WHEN** a person clicks Reject on a pending request's message
- **THEN** the request is rejected

### Requirement: Message shows the outcome
The system SHALL update the Slack message after a decision or expiry so that it shows the outcome and who decided, and SHALL remove the buttons.

#### Scenario: After a decision
- **WHEN** a request is approved or rejected
- **THEN** the message shows the outcome and the name of the person who decided
- **AND** the buttons are no longer shown

#### Scenario: After expiry
- **WHEN** a request expires
- **THEN** the message shows that it expired and the buttons are no longer shown

### Requirement: Late clicks are explained
The system SHALL tell a person, in a message only they can see, when their click came too late to count.

#### Scenario: Click on a decided request
- **GIVEN** a request that was already decided or has expired
- **WHEN** a person clicks a button on its old message
- **THEN** that person sees a private note that the request is already closed
- **AND** the request status does not change

#### Scenario: Private note cannot be sent
- **GIVEN** a click that needs a private note, and Slack fails to send it
- **WHEN** the note fails
- **THEN** the error is logged, the person gets no note, and the request status does not change

### Requirement: Request text is safe for Slack
The system SHALL escape the title and details before posting them, so that text cannot mention channels or users by accident. The system SHALL shorten text that is too long for a Slack message.

#### Scenario: Text with Slack mentions
- **WHEN** a request title contains `<!channel>`
- **THEN** the posted message shows the characters literally and does not notify the channel

#### Scenario: Very long details
- **WHEN** the details are longer than the Slack section limit
- **THEN** the posted message is shortened and still has its Approve and Reject buttons

#### Scenario: Shortening lands inside an escape code
- **WHEN** the shortened text would end in the middle of an escape code such as `&lt;`
- **THEN** the cut moves back before the code, so the message shows no broken fragment

### Requirement: A failed message update does not change the decision
The system SHALL keep a decision that was recorded and log the error if the Slack message cannot be updated afterwards.

#### Scenario: Update fails after approval
- **GIVEN** Slack cannot be reached when the message is updated
- **WHEN** a person approves a request
- **THEN** the request stays "approved", the callback runs once, and the error is logged

### Requirement: Credentials come from the environment
The system SHALL read the Slack tokens and the channel from environment variables and SHALL NOT include any real token, workspace ID or channel name in the repository.

#### Scenario: Missing token
- **WHEN** the system starts without a required Slack token
- **THEN** it stops with an error that names the missing variable and does not print the other values

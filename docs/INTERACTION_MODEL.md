# Interaction Model

Status: Draft v0.2
Last Updated: 2026-03-17

## 1. Canonical Decisions

These decisions are locked for the MVP:

- every successful answer-generation turn inside a session creates a new `run_id`
- `POST /sessions/{session_id}/messages` is the canonical entry point for answer generation and initial action proposal inside an existing conversation
- `POST /questions/ask` remains as a compatibility endpoint that safely creates the first persisted session turn
- the answer response may include zero or one initial action draft
- a run owns zero or one active action proposal in the MVP
- an action proposal may have multiple draft revisions before approval
- every saved draft revision increments `proposal_revision`
- approval is bound to the explicit `proposal_revision` the user reviewed
- all 4 user-facing tools are approval-gated in the MVP
- `cancel` exits approval and returns to editing
- `reject` closes the current proposal without execution
- a rejected proposal is not reopened in the same run in the MVP
- unsupported answers are only shown when the system is in a ready state

## 2. Canonical Flow

1. The frontend checks readiness through `GET /system/status`.
2. The user starts a new local session or selects an existing session in the main workspace.
3. The user sends a turn through `POST /sessions/{session_id}/messages`, or through `POST /questions/ask` when the first turn needs a compatibility session.
4. The backend stores the user turn first, then either creates a new run and answer snapshot or records an assistant error bubble when answer generation fails.
5. If relevant, the backend also returns one initial action draft with `proposal_id`.
6. The user edits the draft through `PUT /runs/{run_id}/action-draft`.
7. The user opens the approval step.
8. If the user cancels approval, the proposal returns to editable draft state.
9. If the user rejects, the proposal is closed and recorded as rejected.
10. If the user approves, the request includes the last reviewed `proposal_revision`.
11. The backend rejects stale revisions, stores an immutable approved payload snapshot for that revision, and executes the tool.
12. The execution result is attached to the run record and shown in history.

## 3. Session, Message, And Run Ownership Model

- one session maps to one conversation
- one session contains many user and assistant messages
- one successful answer-generation turn maps to one run
- one assistant message maps to one run in the MVP
- assistant generation failures are stored as assistant messages without a run
- one run contains one answer snapshot
- one run may contain zero or one action proposal
- one proposal may contain multiple draft revisions before approval
- one proposal stores a revision history list
- one run may contain at most one execution attempt in the MVP
- the main workspace list shows one row per session
- the main workspace only allows deletion at the session level
- the run detail view remains the source of truth for answer, citations, proposal history, approval events, and execution result

## 4. Readiness States

The frontend must distinguish environment readiness from answer outcomes.

### System Readiness

- `system_not_ready`: no seeded corpus has been imported yet
- `seed_import_running`: corpus import or indexing is in progress
- `ready`: the system can answer policy questions

### Workspace Behavior

- unsupported answers are only valid in `ready`
- `system_not_ready` should show a setup message instead of an unsupported answer
- `seed_import_running` should show progress or waiting copy instead of a failed answer state
- the main workspace shows readiness state as read-only product copy
- import and retry controls belong only in the optional admin utility view

## 5. Run And Proposal States

### Answer States

- `answering`
- `answered`
- `partially_answered`
- `unsupported`
- `answer_error`

### Proposal States

- `no_action`
- `action_draft`
- `action_editing`
- `action_validation_error`
- `approval_pending`
- `rejected`
- `approved`
- `executed`
- `execution_failed`

### State Notes

- the initial proposal returned from `POST /questions/ask` enters `action_draft`
- `POST /questions/ask` must not leave an empty compatibility session behind when answer generation fails
- editing a proposal keeps the same `proposal_id` and increments `proposal_revision`
- validation failures move the proposal to `action_validation_error`
- opening the confirmation UI moves the proposal to `approval_pending`
- cancelling approval returns the proposal to `action_editing`
- approving requires a matching `proposal_revision` and stores that exact draft as `approved_payload_snapshot`
- execution success moves the proposal to `executed`
- execution failure moves the proposal to `execution_failed`
- `DELETE /runs/{run_id}` is not part of the end-user flow for session-backed conversations

## 6. Tool Field Matrix

This matrix is the locked user-facing contract for the MVP action editor.

### 6.0 Approval Evidence Block

Every approval screen must show:

- action rationale
- at least one supporting citation
- one or two supporting source snippets
- the exact payload fields being approved

### 6.1 Helpdesk Ticket

Tool:
- `create_helpdesk_ticket(category, title, description, priority)`

Fields:
- `category`: required, enum, default from intent routing
- `title`: required, 10 to 120 chars, default from generated issue summary
- `description`: required, 20 to 1000 chars, default from answer plus evidence summary
- `priority`: required, enum `Low | Medium | High`, default `Medium`

Approval preview:
- category
- priority
- title
- first part of description

### 6.2 Email Draft

Tool:
- `draft_email(recipient, subject, body)`

Fields:
- `recipient`: required, email or internal alias, default from policy contact when known
- `subject`: required, 5 to 120 chars, default from generated summary
- `body`: required, 20 to 2000 chars, default from generated draft

Approval preview:
- recipient
- subject
- first paragraph of body

### 6.3 Calendar Event

Tool:
- `create_calendar_event(title, date, time_range, attendees, notes)`

Fields:
- `title`: required, 5 to 120 chars, default from suggested action title
- `date`: required, `YYYY-MM-DD`
- `time_range`: required, `HH:MM-HH:MM` local time
- `attendees`: optional, list of emails or aliases
- `notes`: optional, up to 1000 chars

Approval preview:
- title
- date
- time range
- attendee count or list
- notes summary

### 6.4 Checklist

Tool:
- `create_checklist(title, items)`

Fields:
- `title`: required, 5 to 120 chars
- `items`: required, 1 to 8 items, each 3 to 120 chars

Approval preview:
- title
- ordered list of checklist items

## 7. History Contract

### History List Fields

- `session_id`
- `title`
- `last_message_at`
- last message excerpt
- latest answer status when available
- latest proposal status when available
- turn count

### Run Detail Fields

- full user question
- answer snapshot
- citations used for the answer
- action rationale when a proposal exists
- latest editable draft when the proposal is still editable
- proposal revision history list
- immutable approved payload snapshot when approval happened
- event timestamps
- execution result summary

Variant rules:

- `no_action` runs show a dedicated empty state instead of action sections
- `rejected` runs show the last reviewed draft and rejection timestamp as read-only
- approved payload sections are hidden when no approval occurred

## 8. Audit Event Timestamps

The run record must preserve these timestamps when available:

- `created_at`
- `answered_at`
- `proposal_created_at`
- `proposal_updated_at`
- `approved_at`
- `rejected_at`
- `executed_at`

## 9. Canonical API Surface

- `GET /system/status`
- `POST /seed/import`
- `GET /documents`
- `POST /questions/ask`
- `PUT /runs/{run_id}/action-draft`
- `POST /runs/{run_id}/approve` with `proposal_revision`
- `POST /runs/{run_id}/reject`
- `GET /runs`
- `GET /runs/{run_id}`
- `POST /evaluations/run`

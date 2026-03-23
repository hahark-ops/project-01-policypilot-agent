# Adapter Contract

Status: Draft v0.1  
Last Updated: 2026-03-17

## Purpose

This document defines the stable boundary between PolicyPilot approval logic and downstream tool adapters.

The contract exists so that:

- approval and audit behavior remain unchanged when mock adapters are replaced,
- live internal integrations can be implemented without changing run or proposal services,
- every execution artifact keeps the same reviewable structure.

## Design Rule

Approval services decide:

- whether a proposal is valid,
- which payload revision is approved,
- when execution starts,
- what immutable payload snapshot is executed.

Adapters decide:

- how the approved payload maps into a downstream system,
- what target system handled the execution,
- what execution metadata and result fields are returned.

## Contract Version

- `tool_adapter.contract.v1`

## Request Envelope

Every adapter receives a request envelope with:

- `contract_version`
- `run_id`
- `tool_name`
- `proposal_id`
- `proposal_revision`
- `approved_at`
- `actor_type`
- `payload`

### Required Semantics

- `run_id` identifies the owning PolicyPilot run.
- `proposal_id` and `proposal_revision` identify the exact approved snapshot.
- `payload` is already normalized and validated by deterministic backend logic before the adapter sees it.
- adapters must not mutate approval state or validation rules.

## Response Envelope

Every adapter returns a response envelope with:

- `contract_version`
- `adapter_name`
- `adapter_kind`
- `target_system`
- `execution_id`
- `idempotency_key`
- `executed_at`
- `status`
- `summary`
- `output`
- `artifact_path`

### Required Semantics

- `status` is `succeeded` or `failed`
- `summary` is short human-readable execution feedback
- `target_system` is the downstream system label, for example `internal.helpdesk`
- `idempotency_key` is derived from `run_id:proposal_id:proposal_revision`
- `output` contains tool-specific downstream fields

## Artifact Structure

Each adapter persists a JSON artifact with:

- top-level execution metadata
- full request envelope
- full response envelope
- compatibility fields `request_payload` and `result`

This keeps the artifact readable both for current UI flows and future adapter migrations.

## Tool-Specific Output Examples

### `create_helpdesk_ticket`

- `ticket_id`
- `queue`
- `assigned_team`
- `sla`

### `draft_email`

- `draft_id`
- `mailbox`
- `recipient`
- `preview`

### `create_calendar_event`

- `event_id`
- `starts_at`
- `ends_at`
- `attendee_count`
- `calendar_name`

### `create_checklist`

- `checklist_id`
- `item_count`
- `owner`
- `status`

## Live Integration Rules

When live adapters replace file-backed mocks:

- they must keep the same request and response envelope fields,
- they may extend `output`, but should not remove required fields,
- they should keep `target_system` stable per integration,
- they should preserve `idempotency_key` behavior so retries remain auditable.

## Non-Goals

This contract does not define:

- authentication or secret management for live adapters,
- retry orchestration policy,
- long-running async callback behavior,
- multi-step transactional rollbacks.

Those can be layered on top later without changing the core approval-to-execution boundary.

# Implementation TODO

Status: Ready For Execution - review fixes applied
Last Updated: 2026-03-17

## 1. Execution Order

Build the MVP in this order:

1. sample corpus and schemas
2. backend ingestion and retrieval
3. grounded answer flow
4. tool proposal and mock execution
5. approval and history UI
6. evaluation, polish, and demo packaging

## 2. Proposed Repository Shape

The repository can be rebuilt with this shape:

```text
frontend/
  app/
  components/
  lib/
backend/
  app/
    api/
    core/
    models/
    schemas/
    services/
    repositories/
  tests/
data/
  policy_corpus/
  evaluation/
storage/
docs/
```

Interaction and UX contracts are locked in `docs/INTERACTION_MODEL.md`.

## 3. Detailed TODO

### Phase 1 - Corpus And Retrieval Foundation

#### 1.1 Corpus Design

- [ ] Choose 8 to 15 sample policy documents or policy sections.
- [ ] Lock the seed corpus source format to Markdown with YAML front matter.
- [ ] Lock required front matter fields: `document_id`, `title`, `category`, `version`.
- [ ] Lock optional front matter fields: `effective_date`, `source_path`.
- [ ] Lock the allowed category enum.
- [ ] Lock section-title extraction to Markdown headings.
- [ ] Lock metadata fields: `document_id`, `title`, `category`, `version`, `effective_date`, `source_path`.
- [ ] Define chunk metadata fields: `chunk_id`, `document_id`, `section_title`, `chunk_index`, `text`, `token_count`.
- [ ] Create a seed corpus folder with realistic policy topics.
- [ ] Document the chosen corpus and why it is sufficient for the demo.

Deliverable:

- seeded policy corpus committed to the repository
- simple schema note in docs or code

#### 1.2 Ingestion Pipeline

- [ ] Implement a seed import command or startup task.
- [ ] Parse the locked Markdown seed format for the first slice.
- [ ] Normalize document metadata and raw text.
- [ ] Chunk each document into retrieval-ready sections.
- [ ] Persist document records and chunk records.
- [ ] Build or refresh a local vector index.

Acceptance:

- a clean checkout can populate the knowledge base with one command
- re-running ingestion does not duplicate records

#### 1.3 Retrieval Service

- [ ] Implement search over chunk embeddings or equivalent vector representation.
- [ ] Return top-k chunks with score, document title, and section.
- [ ] Add a retrieval debug view or backend debug response.
- [ ] Add tests for known-hit and no-hit search cases.

Acceptance:

- at least 5 benchmark questions retrieve relevant evidence

### Phase 2 - Grounded Answering

#### 2.1 Answer Contract

- [ ] Define backend response schema for answers.
- [ ] Include `run_id`, answer text, confidence state, citations, optional action proposal, and latency fields.
- [ ] Define unsupported-answer behavior.
- [ ] Lock the canonical handoff so `POST /questions/ask` creates the run and the initial action draft when relevant.

Suggested response shape:

```json
{
  "run_id": "run_001",
  "answer": "Employees may work remotely up to two days per week with manager approval.",
  "status": "answered",
  "citations": [
    {
      "document_id": "remote-work-policy",
      "title": "Remote Work Policy",
      "section_title": "Eligibility",
      "snippet": "Eligible employees may work remotely up to two days per week..."
    }
  ],
  "action_proposal": {
    "proposal_id": "proposal_001",
    "status": "action_draft",
    "tool_name": "create_helpdesk_ticket",
    "reason": "The policy requires employees to notify IT immediately.",
    "draft_payload": {
      "category": "IT",
      "title": "Report lost laptop",
      "description": "Company laptop was lost during travel.",
      "priority": "High"
    },
    "proposal_revision": 1
  }
}
```

#### 2.2 Answer Logic

- [ ] Implement a grounded answer service using retrieved chunks.
- [ ] Prefer extractive or constrained generation before broader free-form output.
- [ ] Add low-confidence logic when evidence is thin or contradictory.
- [ ] Ensure citations map directly to returned evidence.
- [ ] Ensure unsupported answers are only returned when `GET /system/status` is `ready`.

#### 2.3 Answer Experience

- [ ] Build a question input and answer panel in the frontend.
- [ ] Render citations in a compact but inspectable format.
- [ ] Add states for `answering`, `answered`, `partially_answered`, `unsupported`, and `answer_error`.
- [ ] Add first-run readiness states for `system_not_ready` and `seed_import_running`.

Acceptance:

- users can ask a policy question and inspect the supporting evidence in one screen

### Phase 3 - Tool Suggestions And Execution

#### 3.1 Intent To Tool Mapping

- [ ] Define a narrow intent map for the 4 MVP tools.
- [ ] Write clear trigger rules for when each tool is suggested.
- [ ] Ensure informational questions do not trigger unnecessary tool cards.
- [ ] Ensure initial proposals come back inline from `POST /questions/ask`.

Suggested intent map:

- lost device or access problem -> helpdesk ticket
- reimbursement or contact requirement -> email draft
- leave or scheduled obligation -> calendar event
- multi-step policy compliance task -> checklist

#### 3.2 Tool Schemas

- [ ] Define request and result schemas for each tool.
- [ ] Lock the user-facing field matrix for each tool to match `docs/INTERACTION_MODEL.md`.
- [ ] Define editable parameter defaults.
- [ ] Define per-field validation rules and approval preview rules.
- [ ] Lock the approval evidence block to include rationale, citations, and source snippets.
- [ ] Define mock execution adapters that return realistic result payloads.
- [ ] Add failure simulation hooks for demos and tests.

#### 3.3 Tool Runner

- [ ] Implement a backend tool router.
- [ ] Persist the initial action draft inside the run record.
- [ ] Support draft editing through `PUT /runs/{run_id}/action-draft`.
- [ ] Return the updated `proposal_revision` after each successful draft save.
- [ ] Require `POST /runs/{run_id}/approve` to include the reviewed `proposal_revision`.
- [ ] Reject stale approval requests when the revision token does not match the current draft.
- [ ] Persist an immutable approved payload snapshot before execution.
- [ ] Persist execution result after approval.
- [ ] Return structured result summaries to the frontend.

Acceptance:

- each tool can be proposed, approved, executed, and displayed from a single run record

### Phase 4 - Approval And Audit

#### 4.1 Approval Flow

- [ ] Add an approval dialog or inline approval panel.
- [ ] Require explicit confirmation before helpdesk, email, calendar, or checklist execution.
- [ ] Treat all 4 user-facing tools as approval-gated in the first slice.
- [ ] Record approval status and timestamp.
- [ ] Record proposal rejection status and timestamp.
- [ ] Support cancellation back to editing without closing the draft.

#### 4.2 Run History

- [ ] Design a `run_record` persistence model.
- [ ] Store question, retrieval evidence, answer, proposal, approval, and result.
- [ ] Store full proposal revision history.
- [ ] Store immutable approved payload snapshots.
- [ ] Store `created_at`, `answered_at`, `proposal_created_at`, `proposal_updated_at`, `approved_at`, `rejected_at`, and `executed_at`.
- [ ] Build a recent runs panel or history page.
- [ ] Add a run detail drawer or detail page.

Suggested proposal states:

- `no_action`
- `action_draft`
- `action_editing`
- `action_validation_error`
- `approval_pending`
- `approved`
- `rejected`
- `executed`
- `execution_failed`

Acceptance:

- the last several runs can be inspected without reading raw logs
- each question maps to one run in history
- each run detail shows the approved snapshot when approval happened

### Phase 5 - Evaluation And Hardening

#### 5.1 Evaluation Suite

- [ ] Create a bundled set of benchmark questions.
- [ ] Store expected supporting documents or sections.
- [ ] Store expected answer facts for each evaluation case.
- [ ] Store the expected tool name or `none` for each evaluation case.
- [ ] Store expected payload assertions for action cases.
- [ ] Add checks for retrieval hit, citation presence, answer correctness, and unsupported-question handling.
- [ ] Add checks for suggested-tool correctness and parameter prefill sanity.
- [ ] Add a local command for running the suite.

#### 5.2 Tests

- [ ] Backend unit tests for chunking, retrieval, answer formatting, tool routing, approval gating.
- [ ] API tests for main happy paths and failure paths.
- [ ] Frontend smoke tests for ask -> answer -> approve -> execute -> history.
- [ ] Regression cases for unsupported questions and failed tool runs.

#### 5.3 Demo Readiness

- [ ] Prepare 4 end-to-end demo scripts that match the sample scenarios.
- [ ] Capture screenshots or short recordings.
- [ ] Document current limitations and fake-vs-real execution boundaries.

## 4. Backend Build List

### Core Modules

- [ ] `config` for local paths and feature flags
- [ ] `system_status_service`
- [ ] `document_repository`
- [ ] `chunk_repository`
- [ ] `run_repository`
- [ ] `ingestion_service`
- [ ] `retrieval_service`
- [ ] `answer_service`
- [ ] `tool_router`
- [ ] `approval_service`
- [ ] `history_service`

### API Surface

- [ ] `GET /system/status`
- [ ] `POST /seed/import`
- [ ] `GET /documents`
- [ ] `POST /questions/ask`
- [ ] `PUT /runs/{run_id}/action-draft`
- [ ] `POST /runs/{run_id}/approve` with `proposal_revision`
- [ ] `POST /runs/{run_id}/reject`
- [ ] `GET /runs`
- [ ] `GET /runs/{run_id}`
- [ ] `POST /evaluations/run`

### Persistence

- [ ] pick a simple local store strategy
- [ ] keep records inspectable during development
- [ ] document reset and reseed commands

Recommended starting point:

- SQLite for runs and metadata
- local JSON artifacts for evaluation outputs
- local vector index or lightweight embedded store for retrieval

## 5. Frontend Build List

### Main Screens

- [ ] question workspace
- [ ] system readiness state
- [ ] answer and citations panel
- [ ] action proposal editor
- [ ] approval state UI
- [ ] run history panel or page
- [ ] evaluation or admin utility view if useful

### UX Details

- [ ] preserve the last asked question while loading
- [ ] support quick citation inspection without leaving the page
- [ ] show whether the system answered confidently or conservatively
- [ ] distinguish unsupported answers from not-ready system states
- [ ] show rationale plus supporting evidence in the approval UI
- [ ] render explicit empty states for `no_action` runs and read-only states for `rejected` runs
- [ ] support editing -> validation error -> approval pending -> cancel back to editing
- [ ] make approval and rejection visually distinct
- [ ] make history readable enough for portfolio review

## 6. Suggested Milestones

### Milestone A

Seed corpus, ingestion, retrieval API, retrieval debug proof

### Milestone B

Question answering with citations in the UI

### Milestone C

Tool suggestion and one executed tool end to end

### Milestone D

Approval flow and run history

### Milestone E

Evaluation suite, demo assets, polished README

## 7. Immediate Next Actions

Start here:

1. choose the sample policy corpus topics
2. define metadata and run record schemas
3. scaffold backend and frontend directories
4. implement seed import and retrieval first

## 8. Required Inputs And Prerequisites

Before implementation starts, these inputs should be prepared or explicitly decided.

### Content Inputs

- [ ] sample policy corpus topics are fixed
- [ ] source Markdown policy files are collected
- [ ] document categories are defined
- [ ] benchmark questions for evaluation are drafted
- [ ] demo scenarios are matched to the selected corpus

Suggested initial corpus topics:

- remote work
- leave and PTO
- expense reimbursement
- device loss and security incident reporting
- onboarding and offboarding
- travel policy
- code of conduct
- manager approval rules

### Product And UX Inputs

- [ ] main screen structure is fixed
- [ ] answer card states are defined
- [ ] citation panel behavior is defined
- [ ] action proposal form fields are fixed per tool
- [ ] approval interaction pattern is fixed
- [ ] run history layout and run detail scope are fixed
- [ ] canonical flow matches `docs/INTERACTION_MODEL.md`

Minimum UI states to design before implementation:

- `system_not_ready`
- `seed_import_running`
- empty workspace
- `answering`
- answered with citations
- `partially_answered`
- unsupported answer
- `answer_error`
- `action_draft`
- `action_editing`
- `action_validation_error`
- `approval_pending`
- `rejected`
- `executed`
- `execution_failed`
- history list
- run detail view

### Technical Prerequisites

- [ ] Python runtime version is selected
- [ ] Node.js runtime version is selected
- [ ] backend package manager is selected
- [ ] frontend package manager is selected
- [ ] local storage strategy is confirmed
- [ ] local database choice is confirmed
- [ ] `.env.example` is recreated when code scaffolding starts

Recommended starting baseline:

- Python 3.11+
- Node.js 20+
- FastAPI backend
- Next.js frontend
- SQLite for metadata and runs
- local filesystem storage for seed data and artifacts

### Implementation Decisions To Lock Early

- [ ] retrieval baseline choice
- [ ] chunk size and overlap rules
- [ ] answer generation strategy
- [ ] tool mock response shapes
- [ ] evaluation metrics and pass criteria

Recommended early decisions:

- start with a local embedding or lightweight vector baseline
- prefer extractive or constrained answer composition first
- keep evaluation deterministic enough to rerun in demos

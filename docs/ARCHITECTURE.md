# Architecture

Status: Draft v0.2  
Last Updated: 2026-03-17

## 1. Product Definition

PolicyPilot is a domain-specific workplace agent for internal policy support in security-sensitive environments.

The product is not a generic chatbot. It is a policy-aware agent that can:

- retrieve policy evidence,
- explain answers with citations,
- suggest or execute approved actions.

The trust boundary is intentionally narrow:

- policy text stays in company-controlled storage,
- retrieved chunks stay inside the same controlled runtime,
- initial draft payload generation defaults to local or self-hosted inference only,
- external providers remain optional and disabled by default.

## 2. User Problem

Employees often know what they need to do, but not:

- which policy applies,
- where the latest rule lives,
- what next action should follow.

PolicyPilot reduces this friction by combining retrieval, action routing, and approval.

## 3. Core User Flow

1. User asks a workplace policy question.
2. System creates a new run and retrieves relevant policy documents.
3. Agent produces a grounded answer with citations.
4. Agent returns zero or one editable action draft when appropriate.
5. User edits, approves, rejects, or cancels the action proposal.
6. System stores the approval decision and executes the approved snapshot.
7. System records the result in the run history.

## 4. System Flow

```text
User
  -> Workspace UI
  -> Agent Orchestrator
  -> Retrieval Layer
  -> Policy Knowledge Base
  -> Answer Composer
  -> Tool Router
  -> Tool Executor
  -> Audit Log
  -> UI Response
```

## 5. Initial Technical Direction

- Frontend: Next.js
- Backend: FastAPI
- Retrieval: text-first RAG with vector index
- Agent framework: lightweight orchestration first, LangChain or similar only if needed
- Tools: internal mock tools first
- Evaluation: grounded answer quality and tool execution success

## 6. MVP Bounded System Decisions

To keep the MVP credible and shippable:

- policy ingestion starts with a seeded corpus, not a full admin CMS
- the seeded corpus format is Markdown with YAML front matter metadata
- the corpus requires front matter fields `document_id`, `title`, `category`, and `version`
- the locked category enum is `remote_work`, `leave`, `expenses`, `security`, `it_support`, `travel`, `conduct`, `manager_guidance`
- section titles are derived from Markdown headings
- the first release supports text-first policy content
- tool execution uses realistic mock adapters instead of live enterprise integrations
- tool execution is routed through a registry-backed adapter interface so mock integrations can be replaced incrementally
- the approval-to-adapter boundary is locked by `docs/ADAPTER_CONTRACT.md`
- evaluation artifacts persist summary plus comparison-oriented metadata such as duration, corpus snapshot, failed case IDs, and output distributions
- answer quality is optimized for groundedness before fluency
- persistence can stay local if run history remains inspectable
- `POST /questions/ask` creates the run and the initial action draft when relevant
- approval is bound to the explicit draft revision reviewed by the user
- all 4 user-facing tools are approval-gated in the first slice
- a run owns zero or one active proposal, and one execution attempt at most
- checklist proposals may carry item-level provenance in addition to field-level provenance

## 7. Suggested Runtime Components

The system can be implemented with these backend responsibilities:

- `ingestion_service` for document import, parsing, chunking, and indexing
- `retrieval_service` for top-k policy chunk lookup
- `answer_service` for grounded answer composition and citation mapping
- `tool_router` for intent-to-tool suggestion
- `tool_adapter_registry` for tool-to-adapter resolution
- `tool_executor` for invoking the selected adapter and recording execution artifacts
- `approval_service` for confirmation gating
- `history_service` for audit log persistence and retrieval

## 8. Candidate Data Model

### Policy Document

- `document_id`
- `title`
- `category`
- `version`
- `effective_date`
- `source_path`
- `source_format`

### Policy Chunk

- `chunk_id`
- `document_id`
- `section_title`
- `chunk_index`
- `text`
- `embedding_ref` or retrieval payload

### Run Record

- `run_id`
- `question`
- `retrieved_chunks`
- `answer_text`
- `answer_status`
- `answer_rationale`
- `proposal_id`
- `proposal_revision`
- `tool_name`
- `draft_payload`
- `proposal_revision_history`
- `approved_payload_snapshot`
- `proposal_revision_count`
- `proposal_status`
- `execution_status`
- `execution_result`
- `created_at`
- `answered_at`
- `proposal_created_at`
- `proposal_updated_at`
- `approved_at`
- `rejected_at`
- `executed_at`

## 9. Candidate API Surface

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

## 10. MVP Tools

Initial user-facing action tools should stay narrow.

- `create_helpdesk_ticket(category, title, description, priority)`
- `draft_email(recipient, subject, body)`
- `create_calendar_event(title, date, time_range, attendees, notes)`
- `create_checklist(title, items)`

## 11. Non-Goals For V1

- multi-agent orchestration
- broad personal assistant behavior
- browser automation
- voice interface
- production deployment
- fine-tuning in the first slice

## 12. Quality Criteria

The first successful version should show:

- grounded answers with clear citations,
- action proposals tied to policy context,
- approval flow for all 4 user-facing tools,
- execution artifacts that show what adapter handled the approved payload,
- execution logs that make behavior reviewable.

## 13. Main Risks

- agent scope expands too quickly,
- policy retrieval quality is weak,
- tool execution feels fake or disconnected,
- UI becomes a demo shell without product clarity.

## 15. Local-First Inference Policy

PolicyPilot now separates four LLM decision surfaces:

- `answer_composition`
- `parameter_extraction`
- `tool_routing`
- `proposal_drafting`

Each surface can resolve to `deterministic` or `local_llm`. Retrieval, citation binding, schema validation, approval, execution, and audit timestamps stay deterministic even when local LLM assistance is enabled.

The provider policy is:

- local development default: `ollama_local`
- internal deployment default: `self_hosted_openai_compatible`
- external provider: `external_openai_optional`, disabled by default and operator-only

Every run stores:

- configured or attempted LLM provider,
- model identifier,
- surface-level decision sources,
- deterministic fallback flag,
- fallback reason when assisted inference degrades.

## 14. Design Principle

Keep the system narrow enough that each action feels credible.

Detailed interaction states, run ownership rules, and tool field contracts are defined in `docs/INTERACTION_MODEL.md`.

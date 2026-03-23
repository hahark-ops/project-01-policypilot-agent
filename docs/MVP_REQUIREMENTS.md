# MVP Requirements

Status: Draft v0.3
Last Updated: 2026-03-17

## 1. Product Thesis

PolicyPilot should solve a narrow workplace problem well:

- answer internal policy questions with grounded evidence,
- connect answers to the next credible workplace action,
- require approval before any of the 4 MVP user-facing tools are executed,
- leave a reviewable audit trail.

The MVP is a portfolio slice, not a full enterprise assistant.

## 2. Target Users

### Primary User

An employee who needs a policy answer and may need help completing the next step.

Examples:

- "How many remote days can I use this month?"
- "What is the reimbursement limit for home office equipment?"
- "Who should I contact if my laptop is lost?"

### Secondary User

A reviewer, manager, or demo evaluator who wants to confirm:

- the answer came from real policy evidence,
- the action flow is credible,
- approvals and history are visible,
- limitations are honestly documented.

## 3. MVP User Stories

### US-1 Ask And Verify

As an employee, I can ask a policy question and receive:

- a direct answer,
- cited policy evidence,
- source document and section metadata,
- a safe fallback when the answer is unclear.

### US-2 Continue To Action

As an employee, I can continue from the answer to a relevant next action such as:

- creating a helpdesk ticket,
- drafting an email,
- creating a calendar event,
- creating a checklist.

### US-3 Review Before Execution

As a user, I can review action parameters before execution and explicitly approve or reject the action.

### US-4 Inspect What Happened

As a reviewer, I can inspect a run history that shows:

- the user question,
- retrieved evidence,
- proposed action,
- approval decision,
- execution result.

## 4. Scope Lock

### In Scope

- small seeded policy corpus for demo use
- text-first ingestion
- grounded policy Q and A
- 4 workplace action tools
- approval gate for all 4 user-facing tools
- execution history and basic auditability
- simple evaluation checks

### Out Of Scope

- broad personal assistant behavior
- production SSO or enterprise auth
- external SaaS integrations that require live tenant setup
- browser automation
- voice or multimodal input
- long-running workflow automation
- multi-agent orchestration

## 5. Product Assumptions

- The first release will use a small internal-policy-style demo corpus, not a full company knowledge base.
- Tool execution can use internal mock adapters as long as request, approval, and result states are realistic.
- The first release should prefer credibility and clarity over breadth.
- Seed import is the baseline ingestion path. Admin upload is out of scope for the first implementation slice.
- The seeded corpus format is Markdown with YAML front matter metadata stored in the repository.

## 6. Canonical Interaction Decisions

- every successful answer-generation turn inside a session creates a new `run_id`
- `POST /sessions/{session_id}/messages` is the canonical answer and initial-proposal endpoint for an existing conversation
- `POST /questions/ask` remains as a compatibility endpoint that safely creates the first persisted session turn
- the answer response must return `run_id`
- the initial answer response may include zero or one action draft
- all 4 user-facing tools require approval in the MVP
- one run owns zero or one active action proposal in the MVP
- cancelling approval returns the user to editing
- rejecting a proposal closes that proposal without execution
- a rejected proposal is not reopened in the same run in the MVP
- session deletion is the only end-user deletion flow in the main workspace
- the detailed interaction contract is documented in `docs/INTERACTION_MODEL.md`

## 7. Functional Requirements

### FR-1 Policy Corpus Management

The system must support a seeded Markdown policy corpus that can be indexed for retrieval.

Requirements:

- import Markdown policy documents from `data/policy_corpus/`,
- require YAML front matter fields `document_id`, `title`, `category`, and `version`,
- allow optional front matter fields `effective_date` and `source_path`,
- restrict `category` to `remote_work`, `leave`, `expenses`, `security`, `it_support`, `travel`, `conduct`, or `manager_guidance`,
- store document metadata including title, category, version, and effective date when available,
- derive section titles from Markdown headings,
- split documents into retrievable chunks,
- preserve source references such as section heading and chunk location,
- re-run indexing without manual cleanup.

Acceptance:

- a fresh setup can ingest the sample corpus from the repository,
- at least 8 to 15 seeded Markdown policy documents or equivalent policy sections are searchable,
- retrieval results show document title and section label.

### FR-2 Grounded Question Answering

The system must answer policy questions with evidence-first behavior.

Requirements:

- support multi-turn sessions in the main workspace,
- accept a free-form user question,
- persist every user turn even when answer generation fails,
- create a new run record for each successful answer-generation turn,
- retrieve relevant policy chunks,
- generate a concise answer grounded in retrieved content,
- attach citations to supporting chunks,
- show a no-answer or low-confidence response when evidence is insufficient.

Acceptance:

- every answer response includes `run_id`,
- follow-up questions can continue inside the same session,
- every successful answer includes at least one citation,
- every citation includes document title and source snippet,
- the UI can distinguish between answered, partially answered, and unsupported queries.

### FR-3 Action Recommendation

The system must suggest the next action only when it is relevant to the policy answer.

Requirements:

- map certain policy intents to a limited tool set,
- include a short reason why the action is suggested,
- prefill action parameters from the conversation when possible,
- avoid suggesting actions when the answer is informational only.

Acceptance:

- action cards appear only for supported scenarios,
- each action card shows why it was suggested,
- each action card has a stable `proposal_id`,
- the user can ignore the action and keep the interaction as answer-only.

### FR-4 Tool Execution

The MVP tool set is fixed to four tools:

- `create_helpdesk_ticket(category, title, description, priority)`
- `draft_email(recipient, subject, body)`
- `create_calendar_event(title, date, time_range, attendees, notes)`
- `create_checklist(title, items)`

Requirements:

- tools return structured success or failure responses,
- mock execution should still look like a real product interaction,
- tool inputs must be editable before approval,
- tool inputs must follow the user-facing field matrix defined in `docs/INTERACTION_MODEL.md`,
- tool outputs must be attached to the run record.

Acceptance:

- at least one demo scenario exists for each tool,
- failed tool runs surface a useful error state,
- successful tool runs persist an execution result summary.

### FR-5 Approval Flow

All 4 user-facing tools must require an explicit approval step in the MVP.

Requirements:

- display action parameters before execution,
- display action rationale and supporting evidence in the approval UI,
- require user confirmation to proceed,
- allow rejection or cancel,
- cancel returns the user to an editable draft,
- reject closes the proposal without execution,
- store the approval decision with timestamp,
- store an immutable approved payload snapshot before execution.

Acceptance:

- no tool executes without approval,
- every approval screen shows action rationale plus supporting citations,
- cancelled approvals return to `action_editing`,
- rejected actions are recorded as rejected, not failed,
- the history view clearly distinguishes draft, editing, approval pending, rejected, approved, and executed states.

### FR-6 Audit And Run History

The system must keep a reviewable record of each run.

Requirements:

- persist session metadata and message history for the home workspace,
- persist question, retrieved sources, answer, tool proposal, approval, and execution result,
- persist full proposal revision history,
- persist immutable approved payload snapshots,
- persist step-level timestamps,
- allow recent sessions to be listed in the main workspace UI,
- allow a run detail view or expanded panel,
- include the policy sources that supported the answer or action.

Acceptance:

- a reviewer can inspect the last several runs without checking logs directly,
- each user turn appears as exactly one run in history,
- the main workspace groups related turns into one session,
- each run exposes enough detail to explain why the system behaved as it did,
- each run detail shows the approved snapshot when approval occurred,
- no-action runs and rejected runs render explicit empty or read-only states instead of missing sections.

### FR-7 Evaluation And Guardrails

The MVP must include lightweight quality checks.

Requirements:

- maintain a small evaluation set of policy questions and expected evidence,
- store expected answer facts for each evaluation case,
- store the expected tool name or `none` for each evaluation case,
- store expected payload assertions for action cases,
- track retrieval hit rate and citation coverage,
- validate answer correctness against expected policy content,
- validate whether the suggested tool matches the scenario,
- validate whether prefilled parameters are minimally correct for the scenario,
- verify that unsupported questions do not produce overconfident answers,
- verify that approval gating blocks direct execution.

Acceptance:

- the repository contains at least one bundled evaluation suite,
- evaluation results can be run locally and summarized in a developer-facing view or script output.

## 8. UX Requirements

The MVP UI should support one clear end-to-end flow:

1. start a session and ask a policy question,
2. inspect evidence,
3. continue the conversation or review the optional next action,
4. approve, reject, or cancel,
5. inspect outcome in history.

UI requirements:

- single main workspace for asking questions,
- session list in the left rail,
- multi-turn chat thread in the center panel,
- answer card with citations,
- action card with editable fields,
- approval dialog or inline confirmation state,
- run detail page for approval and execution review,
- the right rail reflects the currently selected assistant turn,
- readiness states must distinguish `system_not_ready`, `seed_import_running`, and `ready`,
- clear empty and error states.

Minimum UI states:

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
- session list
- run detail view

## 9. Non-Functional Requirements

### NFR-1 Trust And Explainability

- never show an answer without linked evidence,
- surface when evidence is weak,
- expose which policy content supported the action suggestion.

### NFR-2 Local Development Simplicity

- the MVP should run locally with minimal infrastructure,
- local file storage and lightweight persistence are acceptable,
- external cloud services should not be required for the first demo.

### NFR-3 Deterministic Demoability

- seeded sample data must produce repeatable demo results,
- example questions and expected tool flows should be documented.

### NFR-4 Reasonable Performance

- retrieval and answer flow should feel interactive for the sample corpus,
- local single-question round trip target: under 5 seconds on a development machine,
- history and citation rendering should not block the main interaction.

### NFR-5 Auditability

- important state changes must be persisted,
- records should be human-readable and easy to inspect during review.

## 10. Sample Demo Scenarios

The MVP should support at least these scenarios:

1. Remote work policy question that returns a cited answer only.
2. Lost laptop policy question that leads to a helpdesk ticket proposal.
3. Expense reimbursement policy question that leads to an email draft.
4. Leave policy question that leads to a calendar event or checklist proposal.
5. Unsupported question that returns a clear limitation response without action.

## 11. Definition Of Done

The MVP is done when all of the following are true:

- seeded corpus ingestion works on a clean setup,
- users can ask policy questions and see citations,
- all 4 tools can be proposed and executed through the UI,
- approval is required before all 4 user-facing tool executions,
- run history is visible and reviewable,
- interaction states and tool contracts are consistent across docs,
- at least one evaluation suite runs locally,
- README explains the product, scope, and limitations clearly.

# Project Plan

Status: Complete - portfolio-ready walkthrough, screenshots, tradeoffs, and presentation flow are now locked  
Last Updated: 2026-03-19

## 1. Objective

Ship a portfolio-ready workplace policy agent that can answer grounded policy questions and execute a small set of work actions with approval.

The delivery story now assumes:

- internal-only by default,
- local or self-hosted inference first,
- deterministic fallback when assisted inference is unavailable,
- operator-controlled evaluation modes instead of end-user provider selection.

## 2. Success Definition

The first portfolio-grade release succeeds if it can:

- ingest a small internal-policy-style corpus,
- answer questions with evidence,
- support 4 user-facing workplace action tools,
- require approval for all 4 user-facing tools,
- show run history and execution results,
- document design choices and limitations clearly.

## 3. Phase Breakdown

### Phase 0 - Repository Reset

Goal:
- reset the previous document AI project and reframe the repository as PolicyPilot.

Done when:
- new folder name is applied,
- old implementation is removed,
- bootstrap docs are recreated.

Status:
- completed

### Phase 1 - Policy Knowledge Base

Goal:
- support policy document ingestion and retrieval.

Tasks:
- define policy document schema
- choose sample corpus
- implement seed import from the locked seed corpus format
- add chunking and indexing
- verify retrieval quality manually

Done when:
- at least one sample policy corpus can be searched reliably.

### Phase 2 - Grounded Answering

Goal:
- answer user questions with citations.

Tasks:
- implement QA endpoint
- format cited answer cards
- show source snippet and document section
- handle no-answer cases cleanly

Done when:
- users can ask policy questions and see grounded evidence.

### Phase 3 - Tool Execution

Goal:
- connect answers to workplace actions.

Tasks:
- define 4 user-facing tools
- lock the action draft and approval state machine
- lock the user-facing field matrix for each tool
- implement tool routing
- add tool result rendering
- keep execution trace for each run

Done when:
- the agent can propose and execute simple tasks tied to policy context.

### Phase 4 - Approval And Audit

Goal:
- add trust and reviewability.

Tasks:
- add approval UI for all 4 user-facing tools
- store action history
- store immutable approved payload snapshots and event timestamps
- surface which documents supported each action
- add simple evaluation checks

Done when:
- users can review and approve actions before execution and inspect history after execution.

### Phase 5 - Portfolio Wrap-Up

Goal:
- present the project as a complete product story.

Tasks:
- polish README
- capture demo screens
- summarize tradeoffs and limitations
- prepare short presentation talking points

Done when:
- the repository communicates the product clearly without external explanation.

Status:
- completed

## 4. Priority Order

1. grounded retrieval
2. trustworthy action flow
3. approval and auditability
4. polish and packaging

## 5. Planning Artifacts

The detailed planning package is split across:

- `docs/MVP_REQUIREMENTS.md` for locked MVP scope and acceptance criteria
- `docs/INTERACTION_MODEL.md` for canonical flow, UX states, and tool field contracts
- `docs/IMPLEMENTATION_TODO.md` for the build sequence and executable tasks

## 6. Immediate Next Steps

- plan complete for the current portfolio release
- optional future work: real internal adapters, richer evaluation coverage, and summary memory for long conversations

# Presentation Flow

## 1. One-Line Pitch

PolicyPilot is a local-first internal policy agent that answers with grounded evidence, proposes workplace actions, and keeps every approval and execution step auditable.

## 2. Demo Order

Use this order for a short portfolio walkthrough:

1. Home chat workspace
   - ask a policy question such as a lost-device or travel-expense scenario
   - show the grounded answer, cited snippets, and proposed action
2. Approval review surface
   - open the selected run
   - show editable draft fields, provenance chips, approval preview, and execution trace
3. Hidden operator evaluation workspace
   - show deterministic baseline vs local-LLM-assisted evaluation runs
   - point out fallback counts, provider mix, and side-by-side comparison

## 3. Talking Points

### Product

- This is not just a chat assistant. It links policy retrieval to the next workplace action.
- The UX separates employee workflow from operator workflow.
- Approval is mandatory before every user-facing action.

### Architecture

- Retrieval, citation binding, validation, approval, and execution stay deterministic.
- LLM assistance is local-first and company-controlled by default.
- External providers are optional and disabled by default.

### Trust and Audit

- Every run stores citations, action proposal state, approval snapshots, and execution results.
- Fallback from assisted inference to deterministic behavior is explicit and persisted.
- Tool execution is isolated behind an adapter contract so internal systems can replace mock adapters later.

## 4. Short Interview Framing

If you need a concise explanation:

- The core design choice was trust over raw model polish.
- I kept the agent grounded with deterministic retrieval and validation.
- I used local-first assisted inference so the product story still fits security-sensitive internal deployment.
- I separated user chat, approval review, and hidden operator evaluation because those are different jobs with different UX needs.

## 5. Optional Questions To Anticipate

- Why not let the LLM do everything?
  - Because approval, validation, and auditability matter more than free-form generation in internal policy flows.
- Why local-first instead of a hosted API?
  - Security-sensitive internal assistants often cannot assume unrestricted external model access.
- What would you do next?
  - Replace mock adapters with real internal systems, strengthen evaluation coverage, and add summary memory for long-running conversations.

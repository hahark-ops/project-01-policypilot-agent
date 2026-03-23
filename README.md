# PolicyPilot

PolicyPilot is a local-first workplace policy agent portfolio project for security-sensitive internal use cases.

It answers policy questions with grounded evidence and can trigger approved workplace actions such as helpdesk tickets, calendar events, and draft emails.

## Current Status

- Status: Phase 9 portfolio wrap-up is complete; the repository is ready for final review
- Started: 2026-03-17
- Repository focus: seeded policy corpus, approval-gated run workflow, local or self-hosted inference, deterministic validation and evaluation
- Current structure: planning docs, sample corpus, FastAPI API, Next.js workspace UI
- Design direction: chat-first main workspace, approval review surface, and operator evaluation workspace are all implemented and aligned to one product language

## Document Map

- Project overview: [README.md](README.md)
- System and product architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Execution plan: [docs/PLAN.md](docs/PLAN.md)
- Local dev and self-hosted deployment guide: [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
- Portfolio tradeoffs: [docs/TRADEOFFS.md](docs/TRADEOFFS.md)
- Presentation walkthrough: [docs/PRESENTATION_FLOW.md](docs/PRESENTATION_FLOW.md)
- Adapter execution contract: [docs/ADAPTER_CONTRACT.md](docs/ADAPTER_CONTRACT.md)
- Detailed MVP requirements: [docs/MVP_REQUIREMENTS.md](docs/MVP_REQUIREMENTS.md)
- Interaction and UX contract: [docs/INTERACTION_MODEL.md](docs/INTERACTION_MODEL.md)
- Detailed implementation TODO: [docs/IMPLEMENTATION_TODO.md](docs/IMPLEMENTATION_TODO.md)
- Working history: [docs/WORKLOG.md](docs/WORKLOG.md)
- Latest demo screens: [generated/demo-screens](generated/demo-screens)

## Project Goal

Build a company-friendly AI agent that:

- searches internal policy and guide documents,
- answers with grounded evidence,
- suggests or executes simple workplace actions,
- keeps session-based conversation history plus auditable per-turn run history.
- keeps policy text and draft generation inside company-controlled infrastructure by default.

## Why This Project

Many internal policy assistants stop at chat. Real workplace value starts when an assistant can:

- find the right policy quickly,
- show where the answer came from,
- connect the answer to the next action.

PolicyPilot is designed to show both agent workflow design and product thinking.

It now assumes a security-sensitive deployment story:

- deterministic retrieval and validation stay in-process,
- LLM assistance defaults to local or self-hosted runtimes,
- external providers stay optional and disabled by default,
- end users do not choose inference providers from the main workspace.

## MVP Scope

The first working version should support:

- policy document ingestion,
- grounded question answering,
- 4 simple workplace action tools,
- approval before all 4 user-facing tools,
- execution history view.

## Portfolio Signals

This project should show:

- practical AI agent product design,
- RAG and tool-calling orchestration,
- local-first secure inference design,
- evaluation and auditability thinking,
- realistic company workflow automation.

## Review Path

If you want to review the project quickly, do it in this order:

1. Read this README for the product story and current scope.
2. Open [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the trust boundary, local-first inference model, and approval flow.
3. Open [docs/TRADEOFFS.md](docs/TRADEOFFS.md) for the reasoning behind local-first inference, deterministic fallback, and adapter portability.
4. Open [docs/PRESENTATION_FLOW.md](docs/PRESENTATION_FLOW.md) for the short demo script and interview talking points.
5. Review the latest UI captures in [generated/demo-screens](generated/demo-screens).

## Current Working Slice

The repository currently supports:

- seeded Markdown policy import into SQLite,
- retrieval-backed `POST /questions/ask` compatibility flow plus canonical session message APIs,
- answer cards with citations and confidence states,
- session list and multi-turn chat thread in the main workspace,
- run detail retrieval for every audited turn,
- editable action drafts with proposal revision tracking,
- approval and rejection flow for the first lost-device helpdesk scenario,
- multi-tool routing for helpdesk, email, calendar, and checklist proposals,
- question-based extraction for dates, time ranges, attendees, expense context, and remote-work checklist details,
- richer mock execution outputs plus approved payload snapshots,
- approval preview provenance for default, extracted, mixed, and user-edited fields plus checklist and attendee item-level provenance,
- file-backed mock tool adapters with per-execution artifact records,
- richer evaluation metadata for duration, corpus snapshot, failed case IDs, provider mix, fallback counts, and tool or answer distributions,
- dedicated run detail pages and a standalone evaluation view,
- local evaluation runs with artifact output, history browsing, filtering, comparison, and workspace summary,
- company-controlled LLM decision surfaces for answer composition, parameter extraction, tool routing, and proposal drafting,
- local-first provider routing for `ollama_local` and self-hosted OpenAI-compatible endpoints,
- operator-only evaluation controls for deterministic baseline vs local-LLM-assisted runs,
- deterministic fallback tracking with persisted provider, source, and failure metadata on every run.
- unsupported questions that require personal system data now render integration-required guidance cards instead of a generic failure line.
- a chat-first main workspace with conversation rail, central thread, and right-side evidence or action context.
- session-based home chat where successful answer turns still create distinct auditable `run_id`s, while generation failures remain visible as assistant error bubbles.
- session deletion is the only end-user deletion flow in the main workspace.
- a dedicated approval review surface aligned to the same product language, with grounded answer, evidence trail, editable draft, approval preview, and execution trace.
- an operator evaluation workspace aligned to the same visual system, with benchmark controls, filtered history, and side-by-side comparison.

## Current UI Direction

The current Next.js UI now follows one coherent product system:

- a chat-first main workspace for everyday employee questions,
- a dedicated approval review surface for action validation and audit,
- a hidden operator evaluation workspace for benchmark and fallback review, kept outside the employee-facing top navigation.

## Demo Screens

Latest captures:

- Home chat workspace: [generated/demo-screens/policypilot-home-chat.png](generated/demo-screens/policypilot-home-chat.png)
- Approval review surface: [generated/demo-screens/policypilot-approval-review.png](generated/demo-screens/policypilot-approval-review.png)
- Operator evaluation workspace: [generated/demo-screens/policypilot-operator-evaluations.png](generated/demo-screens/policypilot-operator-evaluations.png)

## Walkthrough Summary

The fastest live walkthrough is:

1. Ask a policy question in the chat workspace and show grounded citations plus the proposed action.
2. Open the approval review surface and show draft editing, provenance chips, approval preview, and execution trace.
3. Ask a system-data question such as remaining leave balance and show the integration-required guidance card.
4. Open the hidden operator evaluation route and show deterministic baseline versus local-LLM-assisted evaluation history, filter controls, and comparison.

## Final Notes

The repository is now in portfolio-review shape:

- the product story is locked,
- the local-first security narrative is explicit,
- the demo flow is documented,
- the core UI surfaces are polished,
- the remaining work is optional future extension rather than MVP completion.

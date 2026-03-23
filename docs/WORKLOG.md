# Work Log

This log records what changed, why it changed, and what should happen next.

## Logging Rule

Each entry should follow this structure.

```md
## YYYY-MM-DD - Work Title

### Goal
- what this step tried to achieve

### Changes
- what actually changed

### Notes
- decisions, risks, or lessons

### Next
- what should happen after this
```

## 2026-03-17 - PolicyPilot Reset

### Goal
- reset the previous repository and restart around a workplace policy agent concept.

### Changes
- renamed the project folder to `project-01-policypilot-agent`
- removed the previous multimodal document AI implementation
- recreated the repository as a planning-first PolicyPilot workspace
- added fresh bootstrap docs: README, ARCHITECTURE, PLAN, WORKLOG

### Notes
- the previous project had drifted into a different problem space
- the new direction is narrower and more company-friendly
- this reset keeps git history while making the repository easier to explain from day one

### Next
- choose the final public project name
- define the initial sample policy corpus
- break Phase 1 into executable tasks

## 2026-03-17 - MVP Planning Expansion

### Goal
- turn the reset docs into an execution-ready MVP package.

### Changes
- added a dedicated MVP requirements document
- added a detailed implementation TODO document
- added a prerequisites and required-input checklist to the implementation TODO
- updated README to reference the new planning artifacts
- expanded architecture and plan docs with clearer execution anchors

### Notes
- the project now has enough definition to start implementation without reopening the product scope
- the next meaningful work is code scaffolding and sample corpus selection, not more abstract planning

### Next
- choose the sample policy corpus topics and source files
- define the first data schemas in code
- scaffold backend and frontend for the first vertical slice

## 2026-03-17 - Review-Driven Planning Fixes

### Goal
- resolve document ambiguities before implementation starts.

### Changes
- added a dedicated interaction model document
- locked the canonical `ask -> draft -> approve/reject -> execute -> history` flow
- aligned tool contracts across requirements, architecture, and TODO docs
- fixed seed import to a single Markdown plus front matter corpus format
- bound approval to explicit proposal revisions
- expanded the approval screen and run detail contracts for frontend implementation
- expanded audit, evaluation, and readiness-state requirements

### Notes
- the main remaining risk is not planning ambiguity anymore but execution discipline
- frontend and backend can now work against the same run and proposal model

### Next
- choose the actual sample policy corpus files
- scaffold code around the locked API and state model
- start Phase 1 with seed import and system readiness endpoints

## 2026-03-17 - Phase 1 Seed And Scaffold Baseline

### Goal
- turn the planning package into a runnable first implementation slice.

### Changes
- added a seeded Markdown policy corpus with 8 policy documents
- added an initial evaluation fixture aligned with the sample corpus
- scaffolded a new FastAPI backend for `system/status`, `seed/import`, and `documents`
- implemented SQLite-backed document and chunk storage for the seed import baseline
- scaffolded a new Next.js workspace for readiness, corpus import, and document inventory
- added backend tests for readiness and seed import
- created local environment examples for backend and frontend

### Notes
- backend verification passed through corpus parsing checks and pytest
- frontend production build passed after installing local dependencies
- the next implementation risk has moved from setup to retrieval and answer quality

### Next
- implement retrieval search over the imported chunks
- add the first run-owned `questions/ask` endpoint
- extend the frontend from readiness to actual policy Q and A

## 2026-03-17 - Phase 2 Grounded Answering Baseline

### Goal
- turn the imported corpus into an actual question-answering product slice.

### Changes
- added retrieval scoring over imported policy chunks
- implemented `POST /questions/ask` with run creation and cited answers
- added `GET /runs` and `GET /runs/{run_id}` for run-backed history
- stored run records in SQLite with answer status, confidence, citations, and retrieved evidence
- added the first optional action suggestion for lost-device helpdesk scenarios
- expanded the Next.js workspace with question input, answer cards, citations, and recent runs
- added backend tests for answered and unsupported question flows

### Notes
- the current answer generation is deterministic and retrieval-first, not LLM-generated
- this keeps the MVP grounded and testable, but richer phrasing and better ranking will need iteration
- the approval path is still the main missing product contract in the run lifecycle

### Next
- add editable action drafts and proposal revision handling
- implement approval and rejection endpoints
- deepen evaluation from citation presence to answer and action quality

## 2026-03-17 - Phase 3 Approval-Gated Action Flow

### Goal
- close the first editable and approval-gated run lifecycle.

### Changes
- expanded the SQLite run model with proposal history, approved snapshot, execution result, and event timestamps
- implemented `PUT /runs/{run_id}/action-draft`
- implemented `POST /runs/{run_id}/approve` with stale revision rejection
- implemented `POST /runs/{run_id}/reject`
- added mock execution summaries for approved actions
- expanded the Next.js workspace with proposal editing, approval preview, rejection, revision history, and execution result rendering
- added backend tests for revision incrementing, stale approval rejection, execution success, and rejected read-only behavior

### Notes
- approval preview is currently a frontend-local state; the backend persists only the result of approve or reject
- the first complete action flow only covers the lost-device helpdesk scenario, while the other tool types are validated and mock-executable once routed
- the next risk is less about mechanics and more about routing breadth and evaluation quality

### Next
- expand action routing to email, calendar, and checklist scenarios
- add evaluation fixtures for draft quality, stale approvals, and execution summaries
- decide whether a dedicated multi-run detail page is needed beyond the current workspace surface

## 2026-03-17 - Phase 4 Multi-Tool Routing And Evaluation Baseline

### Goal
- expand beyond the first single action scenario and add a deterministic local quality loop.

### Changes
- expanded proposal routing to cover reimbursement email, leave calendar updates, and remote-work checklist scenarios
- refactored question answering so local evaluations can reuse the same core answer generation without creating runs
- implemented `POST /evaluations/run`
- added evaluation schemas, JSON artifact output, and storage for local evaluation runs
- added an evaluation panel in the workspace UI
- expanded the bundled evaluation suite to cover helpdesk, email, calendar, checklist, and unsupported cases
- added backend coverage for the evaluation endpoint against the repository corpus

### Notes
- the evaluation suite is intentionally deterministic and now passes end-to-end against the bundled corpus
- proposal routing still relies on heuristic intent matching and fixed prefill templates rather than full extraction from natural language
- this is strong enough for portfolio demos, but more nuanced real-world input handling is still open work

### Next
- improve parameter extraction for dates, attendees, and scenario-specific details
- decide whether the current single-page workspace should split into dedicated run detail and evaluation views
- consider whether a configurable LLM answer layer is worth adding on top of the deterministic baseline

## 2026-03-17 - Phase 4 Dedicated Review Surfaces

### Goal
- split audit and quality review out of the home workspace without removing the existing single-screen flow.

### Changes
- added `frontend/app/runs/[runId]/page.tsx` for a standalone run detail surface
- added `frontend/app/evaluations/page.tsx` for a dedicated evaluation surface
- extracted shared UI helpers into `frontend/components/policy-pilot-shared.ts`
- extracted reusable run rendering into `frontend/components/run-detail-panel.tsx`
- linked the home workspace to both dedicated views and refreshed status copy

### Notes
- the workspace still supports quick ask and review, but deep inspection no longer depends on one long page
- evaluation results are still ephemeral in the UI even though JSON artifacts are written to disk
- the next backend quality step is preserving evaluation history and widening execution realism

### Next
- persist evaluation run metadata so the evaluation view can browse previous artifacts
- improve parameter extraction for dates, attendees, and checklist item generation
- make mock execution outputs more scenario-specific for email, calendar, and checklist actions

## 2026-03-17 - Phase 4 Evaluation History Surface

### Goal
- make the dedicated evaluation page useful after the latest run by exposing prior evaluation artifacts through the API.

### Changes
- added `GET /evaluations` and `GET /evaluations/{evaluation_id}` on top of the existing artifact directory
- extended evaluation response models with `evaluation_id` and `generated_at`
- updated backend tests to validate evaluation run history and detail retrieval
- expanded the evaluation UI so users can switch between previously generated evaluation artifacts

### Notes
- history is still file-backed rather than database-backed, which keeps the implementation small and transparent
- this is enough for local portfolio usage, but richer filtering or comparison will likely want persisted metadata later

### Next
- improve parameter extraction for dates, attendees, and checklist item generation
- make mock execution outputs more scenario-specific for email, calendar, and checklist actions
- decide whether evaluation history needs comparison views or artifact diff summaries

## 2026-03-17 - Phase 4 Parameter Extraction And Evaluation Hardening

### Goal
- make action drafts less template-like by extracting concrete details from the user question and locking those expectations into tests and evaluation cases.

### Changes
- added question-based extraction for lost-device details such as device type, location, time hint, and sensitivity note
- added calendar extraction for explicit dates, time ranges, and attendee aliases or emails
- added reimbursement extraction for amount and equipment context in draft email payloads
- added remote-work checklist extraction for requested date and setup details such as VPN and accessories
- expanded mock execution outputs so run detail shows more action-specific results
- added backend regression tests and a stricter evaluation suite assertion for extraction-sensitive scenarios

### Notes
- extraction remains heuristic and deterministic; it is much better than static defaults, but still not a full parser for arbitrary natural language
- the evaluation suite now passes completely against the bundled corpus with the new payload-sensitive calendar case
- this keeps the MVP portfolio-friendly without introducing LLM variance into action payload generation

### Next
- make mock execution outputs closer to real downstream integrations instead of metadata-only placeholders
- decide whether approval preview should visually distinguish extracted fields from untouched defaults
- evaluate whether a small structured extraction layer or optional LLM assist is worth the added complexity

## 2026-03-17 - Phase 4 Execution Realism And Approval Provenance

### Goal
- make approval and execution states easier to trust by showing more realistic downstream results and clearly labeling where each proposed field came from.

### Changes
- expanded mock execution outputs with queue, team, SLA, schedule, mailbox, and checklist ownership metadata
- added `draft_field_sources` to action proposals, revision history, and approved payload snapshots
- preserved provenance through draft edits by marking changed fields as `user_edited` while keeping unchanged extracted or default values
- updated the approval preview and approved snapshot UI to show field-level provenance chips
- added backend regression coverage for provenance and richer execution outputs

### Notes
- provenance is currently field-level, which is sufficient for dates, attendees, and email fields but still coarse for mixed checklist item lists
- execution is still mocked, but the result cards now look much closer to an actual helpdesk, calendar, or email system handoff
- this keeps the demo deterministic while improving reviewability and perceived product completeness

### Next
- decide whether to keep mock execution file-backed or introduce a tool adapter interface for future real integrations
- decide whether proposal provenance should expand from field-level to item-level for checklist entries
- decide whether deterministic answering should stay primary once optional LLM generation is introduced

## 2026-03-17 - Phase 5 File-Backed Tool Adapter Interface

### Goal
- replace the in-service mock execution branch with a registry-backed adapter interface that can keep deterministic mock behavior while making future live integrations easier to swap in.

### Changes
- added `tool_adapters.py` with a shared file-backed mock adapter base and per-tool adapters for helpdesk, email, calendar, and checklist actions
- routed proposal approval execution through the adapter registry instead of hard-coded branches inside `proposals.py`
- added execution artifact files under the runtime storage directory and surfaced their paths in execution outputs
- expanded backend regression tests to confirm adapter metadata and artifact persistence for approved runs
- added `POLICYPILOT_EXECUTION_OUTPUT_DIR` to the backend environment example

### Notes
- execution remains deterministic and local, but it now leaves behind adapter-specific artifacts that can be inspected outside the run record itself
- the current adapter contract is intentionally small: input payload in, structured execution result out, artifact persisted by the adapter
- this isolates future live adapter work from the approval and run-history services

### Next
- decide whether proposal provenance should expand from field-level to item-level for checklist entries
- persist richer evaluation metadata if artifact-file history becomes too thin for filtering and comparison
- decide what the first real adapter contract should look like if the file-backed mocks are replaced by live integrations

## 2026-03-17 - Phase 6 Checklist Item-Level Provenance

### Goal
- make checklist approvals easier to review by labeling which individual checklist items came from defaults, extracted context, or later user edits.

### Changes
- added `draft_list_item_sources` to action proposals, revision history, and approved payload snapshots
- generated checklist item-level provenance during question answering so date-driven and setup-driven items are distinct from untouched defaults
- preserved list item provenance through draft edits by matching unchanged items and marking new or changed items as `user_edited`
- updated the approval preview and approved snapshot UI to show per-item provenance chips for checklist payloads
- added regression tests for initial checklist item provenance and edit-to-approval preservation

### Notes
- checklist arrays now have better reviewability than other list payloads because each item can be traced separately
- attendee arrays still remain field-level only, so checklist is currently the most granular provenance surface in the product
- this keeps the deterministic MVP flow while making approval UX materially more inspectable

### Next
- persist richer evaluation metadata if artifact-file history becomes too thin for filtering and comparison
- decide whether attendee arrays should also get item-level provenance
- decide what the first real adapter contract should look like if the file-backed mocks are replaced by live integrations

## 2026-03-17 - Phase 7 Evaluation Metadata Persistence

### Goal
- make evaluation history more useful for comparison by persisting more than pass rates and artifact paths.

### Changes
- added persisted evaluation metadata for duration, corpus snapshot, failed case IDs, answer-status mix, and actual-tool distribution
- surfaced the new metadata in both evaluation summary responses and evaluation history responses
- updated the evaluation UI to show duration, corpus snapshot, failed cases, and distribution summaries
- added regression coverage for metadata-rich evaluation runs and compatibility with legacy artifacts that do not include metadata

### Notes
- evaluation history is still artifact-backed, but each artifact now carries enough structured metadata to support lightweight comparison without reprocessing every case
- legacy artifacts remain readable because missing metadata is synthesized from the stored case results
- this keeps the current storage model simple while making the QA surface much more informative

### Next
- decide whether to keep deterministic answer composition or add an optional LLM-backed generation mode later
- decide what the first real adapter contract should look like if the file-backed mocks are replaced by live integrations
- decide whether attendee arrays should also get item-level provenance
- decide whether the evaluation UI should support side-by-side comparison or metadata filters across prior runs

## 2026-03-17 - Phase 8 Configurable LLM Answer Mode

### Goal
- add an LLM-backed answer composer without giving up deterministic retrieval, citations, approvals, or the existing regression suite.

### Changes
- added configurable answer modes: `deterministic`, `auto`, and `llm`
- kept retrieval, citation selection, tool routing, and approval state deterministic while letting only the final answer wording use the OpenAI Responses API
- added lazy OpenAI SDK integration with deterministic fallback when `OPENAI_API_KEY` or the SDK is unavailable
- stored both `requested_answer_mode` and actual `answer_mode` on each run so fallback behavior is auditable
- surfaced answer mode in question responses, run summaries, run detail views, and evaluation metadata
- kept the evaluation suite deterministic by default through a separate `POLICYPILOT_EVALUATION_ANSWER_MODE` setting
- added regression coverage for fallback behavior, mocked LLM success, and evaluation metadata for answer-mode counts

### Notes
- `auto` is the safest default because it uses the LLM when the environment is configured but keeps the product usable offline or in test environments
- the LLM is only allowed to rewrite grounded content; unsupported answers still remain conservative and deterministic
- this improves answer naturalness for portfolio demos while preserving reproducibility where it matters most

### Next
- decide what the first real adapter contract should look like if the file-backed mocks are replaced by live integrations
- decide whether attendee arrays should also get item-level provenance
- decide whether the evaluation UI should support side-by-side comparison or metadata filters across prior runs
- decide whether LLM composition should become the portfolio default once a live API key is present

## 2026-03-17 - Phase 8 Local-First Secure LLM Reframe

### Goal
- realign the product with a security-sensitive internal deployment model instead of an external-API-first story.

### Changes
- replaced the answer-only LLM toggle path with a provider-neutral orchestration layer for local or self-hosted inference
- expanded assisted decision surfaces to answer composition, parameter extraction, tool routing, and proposal drafting
- kept retrieval, citation binding, validation, approval, execution, and audit timestamps deterministic
- persisted provider, model, decision source, degradation, and fallback metadata on runs and evaluation artifacts
- removed inference selection from the main workspace and moved operator control to the evaluation surface
- updated system status, run detail, and evaluation views to show deployment policy, provider mix, and deterministic fallback reasons
- updated regression coverage for local-LLM success, deterministic fallback, disabled external providers, and evaluation provider counts

### Notes
- the repository now tells a more credible internal-agent story because policy text and draft generation stay inside company-controlled infrastructure by default
- external providers still exist as optional adapters, but they are disabled by default and no longer shape the main product narrative
- this keeps the project portfolio-friendly while matching realistic enterprise security constraints much more closely

### Next
- define the first real internal adapter contract beyond file-backed mocks
- decide whether attendee arrays should also get item-level provenance
- decide whether evaluation history should support side-by-side comparison or richer metadata filters

## 2026-03-17 - Phase 8 Real Adapter Contract

### Goal
- lock the approval-to-execution boundary so file-backed mocks can be replaced by live internal integrations without changing run or proposal services.

### Changes
- introduced a typed tool adapter request envelope with run id, proposal id, proposal revision, approved timestamp, and normalized payload
- introduced a typed tool adapter response envelope with contract version, target system, idempotency key, execution id, and tool-specific output
- updated mock adapters to persist full request and response envelopes in execution artifacts while keeping backward-compatible `request_payload` and `result` fields
- updated approval execution so adapters receive the approved snapshot metadata instead of only the raw payload
- added an explicit adapter contract document for future live integration work
- expanded regression coverage for contract metadata, target system labeling, and artifact envelope structure

### Notes
- the adapter contract is now stable enough to support a later move from file-backed mocks to real internal systems
- approval, validation, and audit logic remain upstream and deterministic; adapters only map approved payloads into downstream systems
- idempotency is now explicit at the contract boundary through `run_id:proposal_id:proposal_revision`

### Next
- decide whether attendee arrays should also get item-level provenance
- decide whether evaluation history should support side-by-side comparison or richer metadata filters
- document the local development path versus the self-hosted deployment path for the active inference provider

## 2026-03-18 - Phase 8 Attendee Item-Level Provenance

### Goal
- make calendar approval review as precise as checklist review by tracking attendee provenance per item instead of only per field.

### Changes
- added attendee item-level provenance during calendar proposal generation
- preserved attendee item provenance through draft edits using the existing list-item merge rules
- kept approved payload snapshots aligned with attendee item provenance after approval
- expanded regression coverage for attendee extraction, edit preservation, and approved snapshot persistence

### Notes
- the UI already supported generic list-item provenance, so the main work was in backend generation and persistence
- attendee review is now more trustworthy because extracted attendees and user-added attendees are no longer merged into one field-level label

### Next
- decide whether evaluation history should support side-by-side comparison or richer metadata filters
- document the local development path versus the self-hosted deployment path for the active inference provider

## 2026-03-18 - Phase 8 Evaluation History Comparison And Filtering

### Goal
- make stored evaluation artifacts easier to inspect by letting operators filter history and compare two runs without re-running the suite.

### Changes
- added evaluation history filters for requested decision mode, fallback presence, and dominant provider
- added side-by-side comparison selection so two stored evaluation runs can be inspected together
- added comparison snapshot cards showing pass counts, retrieval or tool or fact rates, dominant provider, and fallback counts
- updated the evaluation history sidebar to reflect the active filters instead of always showing the full artifact list
- updated project docs so the comparison and filtering work is reflected in the current working slice and next-step list

### Notes
- the comparison view stays intentionally lightweight and artifact-backed, using persisted metadata instead of recomputing case diffs
- this gives operators a practical review surface for deterministic baseline runs versus local-LLM-assisted runs without adding new backend complexity
- the next wrap-up value is no longer more evaluation navigation, but better deployment guidance and polished demo material

### Next
- document the local development path versus the self-hosted deployment path for the active inference provider
- capture updated operator-focused demo screens for the evaluation and approval surfaces
- summarize final portfolio tradeoffs around local-first inference, deterministic fallback, and adapter portability

## 2026-03-18 - Phase 8 Local Dev Versus Self-Hosted Deployment Guide

### Goal
- lock the operating story for local-first inference so the repository explains both developer setup and internal deployment without ambiguity.

### Changes
- added a deployment guide covering local development and self-hosted internal deployment modes
- documented the trust boundary, active runtime config keys, and deprecated compatibility keys
- described recommended defaults for `ollama_local` and `self_hosted_openai_compatible`
- documented operator policy for decision modes, fallback expectations, and external-provider handling
- linked the new deployment guide from the repository entrypoint and updated the project plan to remove deployment guidance from the immediate next-step list

### Notes
- this step is documentation only, but it closes an important product-story gap between local prototype use and the intended internal deployment narrative
- the next portfolio value is less about backend capability and more about demo polish, visual walkthrough quality, and explicit tradeoff communication

### Next
- capture updated operator-focused demo screens for the evaluation and approval surfaces
- summarize final portfolio tradeoffs around local-first inference, deterministic fallback, and adapter portability
- tighten final UI polish for the portfolio walkthrough and screenshot set

## 2026-03-18 - Phase 9 Stitch Chat-First Redesign Direction

### Goal
- replace the current dashboard-heavy visual direction with a more recognizable AI agent product layout before the final portfolio polish pass.

### Changes
- reviewed the current workspace, run detail, and evaluation surfaces against the intended agent-product narrative
- generated three Stitch concepts for the new target layout:
  - a chat-first PolicyPilot workspace,
  - an approval review surface with grounded answer and editable draft,
  - an operator evaluation dashboard for deterministic baseline versus local-LLM-assisted comparisons
- locked the design direction around a left history rail, central conversation canvas, right evidence or action panel, and a separate operator workspace
- updated the project plan and repository entrypoint so the portfolio wrap-up now explicitly includes a Stitch-backed chat-first UI pass

### Notes
- the current shipped UI remains functional and accurate for the product workflow, but it does not yet sell the “internal AI agent” story strongly enough
- the Stitch outputs are being treated as product concepts, not as production-ready code
- the next implementation value is to translate the approved chat-first concept into the existing Next.js app without dropping citations, approval provenance, or operator evaluation capability

### Next
- rebuild the main workspace around the chat-first layout
- adapt the approval flow to the new side-panel or split-view presentation
- preserve the operator evaluation surface as a separate workspace while aligning it visually with the new product direction

## 2026-03-19 - Phase 9 Main Workspace Chat-First Rebuild

### Goal
- translate the approved Stitch concept into the production Next.js workspace without losing grounded evidence, approval controls, or local-first runtime context.

### Changes
- replaced the previous dashboard-heavy home workspace with a three-column chat-first layout
- added a left conversation rail for recent runs and operator controls
- moved the main question flow into a central chat thread with explicit user and assistant message treatment
- moved citations, runtime trust-boundary metadata, and action-draft editing into a right-side evidence and action context panel
- preserved draft editing, approval preview, rejection, approved snapshot, and execution-result entry points inside the new layout
- shifted the visual system from the previous warm paper look toward a cooler enterprise palette aligned with the Stitch concept
- updated project docs so the remaining UI work now focuses on the dedicated run-detail and evaluation surfaces instead of the home workspace

### Notes
- this step intentionally leaves the dedicated run-detail route and the operator evaluation route structurally intact; they are the next surfaces to visually align
- the home workspace now reads much more like an internal AI assistant product while still exposing deterministic fallback and evidence state
- operator controls remain present, but they are demoted into the sidebar instead of dominating the user-facing workspace

### Verification
- `frontend`: `npm run build`

### Next
- align the dedicated run-detail and approval review surface with the new chat-first product language
- align the operator evaluation surface with the same system while keeping it clearly operator-only
- capture updated demo screens for the rebuilt workspace and the remaining surfaces

## 2026-03-19 - Phase 9 Approval Review Surface Alignment

### Goal
- bring the dedicated run-detail and approval-review route into the same chat-first product language as the rebuilt home workspace.

### Changes
- replaced the old generic review shell with a dedicated approval-review layout using a main audit column and a supporting right-side context rail
- rewrote the run detail header so the question, status, confidence, answer mode, and provider metadata read like one focused review surface instead of a leftover dashboard page
- grouped the grounded answer, cited evidence, editable draft, approval preview, approved snapshot, execution result, and revision history into a clearer single-run review narrative
- added new `review-*` layout classes and updated shared card tones so the review route now visually matches the cooler enterprise palette introduced in the home workspace
- updated project docs so the remaining UI wrap-up work now concentrates on the operator evaluation surface, demo captures, and final polish

### Notes
- the underlying approval and audit functionality did not change in this step; the work was presentation and visual hierarchy only
- the review route now feels much closer to a real AI agent approval experience, with the audit metadata demoted to a supporting rail instead of competing with the main answer flow
- some shared card styles were cooled down as part of this pass so the route would not visually regress back to the older warm-paper system

### Verification
- `frontend`: `npm run build`

### Next
- align the operator evaluation surface with the same product system while keeping it clearly operator-only
- capture updated demo screens for the chat workspace, approval review surface, and operator evaluation surface
- summarize final tradeoffs for local-first inference, deterministic fallback, and adapter portability

## 2026-03-19 - Phase 9 Operator Evaluation Surface Alignment

### Goal
- move the standalone evaluation route into the same product language as the rebuilt workspace and approval-review surfaces while keeping it clearly operator-only.

### Changes
- replaced the old `page-shell` dashboard wrapper with a dedicated operator console layout using a hero, workbench, and right-side artifact rail
- regrouped the evaluation flow into explicit sections for benchmark execution, history filtering, side-by-side comparison, suite summary, and case-level review
- added new `ops-*` layout classes so the evaluation route now shares the same cooler enterprise palette, spacing rhythm, and glass-panel treatment as the rest of the product
- kept all evaluation capabilities intact, including deterministic versus local-LLM-assisted mode selection, provider or fallback metadata, filtered history, and comparison snapshots
- updated project docs so the remaining wrap-up work is now limited to demo capture, tradeoff explanation, and final polish

### Notes
- this step is still presentation-focused; no backend evaluation behavior changed
- the evaluation route now reads more like an internal operator console for an AI product and less like a generic admin page
- the three major user-facing surfaces now share one coherent design system, which makes the final screenshot and portfolio pass much more straightforward

### Verification
- `frontend`: `npm run build`

### Next
- capture updated demo screens for the chat workspace, approval review surface, and operator evaluation surface
- summarize final tradeoffs for local-first inference, deterministic fallback, and adapter portability
- tighten final UI polish for the portfolio walkthrough and screenshot set

## 2026-03-19 - Phase 9 Demo Screenshot Capture

### Goal
- capture a fresh visual set for the rebuilt chat workspace, approval-review route, and operator evaluation console.

### Changes
- started the local backend and frontend against the existing seeded corpus and stored runs
- captured updated PNG screens for:
  - `generated/demo-screens/policypilot-home-chat.png`
  - `generated/demo-screens/policypilot-approval-review.png`
  - `generated/demo-screens/policypilot-operator-evaluations.png`
- verified that the screenshot set reflects the new chat-first home surface, the dedicated approval review surface, and the operator evaluation console
- linked the demo-screen directory from the repository entrypoint and removed screenshot capture from the immediate next-step list

### Notes
- the approval-review capture currently uses the latest `action_draft` run so the screen shows the review surface before approval
- the stored evaluation artifacts and runs were sufficient for capture, so no new backend data generation was required
- the remaining wrap-up value is now in explanation and polish rather than new surface coverage

### Verification
- local backend and frontend were started successfully for capture
- screenshot files were generated under `generated/demo-screens`

### Next
- summarize final tradeoffs for local-first inference, deterministic fallback, and adapter portability
- tighten final UI polish for the portfolio walkthrough and screenshot set

## 2026-03-19 - Phase 9 Portfolio Tradeoff Summary

### Goal
- lock the final explanation for why PolicyPilot chose local-first inference, deterministic fallback, and adapter portability instead of a simpler but less credible architecture.

### Changes
- added a dedicated tradeoff document covering:
  - local-first inference as the default internal-agent position,
  - deterministic fallback as the safety and auditability mechanism,
  - adapter portability as the migration boundary between MVP mocks and future internal systems
- framed the benefits and costs of each decision so the repository can support portfolio walkthroughs and interview discussion without hand-waving
- linked the new tradeoff document from the repository entrypoint
- removed tradeoff summarization from the immediate next-step list because the explanation is now locked

### Notes
- this step is documentation only, but it matters because the project story is now explicit instead of implied across scattered docs
- the document is intentionally opinionated: it explains why the MVP favors trust boundary clarity and graceful degradation over raw hosted-model polish
- the remaining work is now almost entirely presentation polish

### Next
- tighten final UI polish for the portfolio walkthrough and screenshot set

## 2026-03-19 - Phase 9 Final UI Polish Pass

### Goal
- tighten the last visible rough edges across the chat workspace, approval review, and operator evaluation surfaces before the final portfolio walkthrough pass.

### Changes
- fixed the user-message alignment bug in the main chat workspace so the right-aligned conversation pattern now renders correctly
- added stronger panel sheen, softer shadow layering, and more consistent card surfaces across chat, review, and operator layouts
- made desktop side rails sticky for the workspace, review, and operator surfaces so long pages keep their supporting context visible
- cooled down leftover warm states such as the comparison and run-history cards so the product now reads as one consistent enterprise system
- improved typography and chip density for titles, metadata pills, and conversation surfaces to reduce visual noise without changing product behavior

### Notes
- this was a presentation-only pass; no backend logic or API contracts changed
- the main user-visible bug fixed here was the clipped user chat bubble from the previous screenshot set
- the project is now in walkthrough-cleanup territory rather than active feature work

### Verification
- `frontend`: `npm run build`

### Next
- do final walkthrough cleanup for the portfolio README, screenshots, and presentation flow

## 2026-03-19 - Phase 9 Final Walkthrough Cleanup

### Goal
- close the last portfolio wrap-up task by locking the review path, short presentation flow, and refreshed screenshot set.

### Changes
- updated the repository entrypoint so the current status now reads as portfolio-ready instead of wrap-up in progress
- added a `docs/PRESENTATION_FLOW.md` document covering:
  - one-line project pitch,
  - recommended live demo order,
  - product, architecture, and trust-boundary talking points,
  - likely interview follow-up questions
- tightened the README review flow so a reviewer can move from overview to architecture, tradeoffs, presentation flow, and demo screens without guessing
- marked the current plan as complete for the portfolio release and moved further work into optional future extensions
- refreshed the demo screenshot set after the last UI polish pass so the visual assets match the final product surfaces

### Notes
- this step intentionally focused on reviewer clarity rather than new functionality
- the end state is that the repository now explains both what the product does and how to present it
- any further work from here is polish beyond the current portfolio release or feature expansion

### Verification
- `frontend`: `npm run build`
- refreshed screenshot files under `generated/demo-screens`

### Next
- optional future work only

## 2026-03-20 - Session-Based Multi-Turn Chat Refactor

### Goal
- upgrade the home workspace from a single-turn run history into a real session-based multi-turn chat model while keeping run-level approval, execution, and auditability intact.

### Changes
- added `sessions` and `messages` tables and extended `runs` with `session_id`, `user_message_id`, `assistant_message_id`, and `turn_index`
- added automatic backfill so existing one-turn runs become synthetic sessions with linked user and assistant messages
- introduced session APIs for listing, reading, deleting, and posting new turns
- preserved `POST /questions/ask` as a compatibility endpoint that now creates the first persisted session turn without leaving empty sessions behind
- updated the home workspace to render a session list in the left rail and a multi-turn message thread in the center panel
- kept approval, rejection, execution, and run detail flows anchored to `run_id`
- passed the recent six-message conversation window into the local-LLM decision path for follow-up turns
- refreshed requirements and interaction docs so they now describe `session -> message -> run` ownership clearly

### Verification
- `backend`: `.venv/bin/python -m pytest backend/tests/test_seed_import.py -q`
- `frontend`: `./node_modules/.bin/tsc --noEmit`
- `frontend`: `npm run build`

### Next
- restart the production preview servers and perform a live browser smoke test against the new session flow

## 2026-03-20 - Post-Wrap QA And Support-Card Refresh

### Goal
- validate the latest UI behavior after the topbar, Korean copy, and support-card changes, then refresh demo assets and walkthrough text to match the current product.

### Changes
- added a system-integration-required support card for unsupported questions that need personal HR or system data
- tightened Korean retrieval handling so supported Korean policy questions still resolve to grounded answers while unsupported personal-data questions degrade cleanly
- fixed the run persistence layer after the new `support_card` field was added
- reran the final home, approval, and evaluation screenshots against the live local app and replaced the files under `generated/demo-screens`
- updated the README walkthrough so reviewers now see the unsupported integration-needed path as part of the live product story

### Verification
- `backend`: `.venv/bin/python -m pytest backend/tests/test_seed_import.py -q`
- `frontend`: `npm run build`
- live browser capture against local frontend and backend servers

### Next
- optional future work only

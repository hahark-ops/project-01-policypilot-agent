# Deployment Guide

Status: Draft v0.1  
Last Updated: 2026-03-18

## 1. Purpose

This guide explains how PolicyPilot should run in:

- local development mode for portfolio work and developer verification
- self-hosted internal deployment mode for a company-controlled runtime

The product assumption is unchanged across both modes:

- policy text stays in company-controlled storage
- retrieval and validation stay deterministic and in-process
- LLM assistance is local or self-hosted first
- external providers stay optional and disabled by default

## 2. Deployment Modes

### Local Development

Use this mode when:

- building features on a laptop
- running seeded evaluations locally
- validating local-LLM-assisted behavior with a developer runtime

Default runtime:

- backend: FastAPI
- frontend: Next.js
- database: local SQLite
- storage: local `storage/`
- LLM provider: `ollama_local`

Recommended defaults:

- `POLICYPILOT_DECISION_MODE=local_llm_assisted`
- `POLICYPILOT_EVALUATION_DECISION_MODE=deterministic`
- `POLICYPILOT_LLM_PROVIDER=ollama_local`
- `POLICYPILOT_LLM_BASE_URL=http://localhost:11434`
- `POLICYPILOT_LLM_MODEL=qwen3.5:9b`
- `POLICYPILOT_LLM_TIMEOUT_SECONDS=45`
- `POLICYPILOT_EXTERNAL_LLM_ENABLED=false`

### Self-Hosted Internal Deployment

Use this mode when:

- presenting the product as an internal company deployment
- routing inference through a private gateway or internal inference cluster
- keeping policy evidence and proposal generation inside a controlled network boundary

Default runtime:

- backend: FastAPI
- frontend: Next.js
- database: SQLite for MVP or internal managed database later
- storage: company-controlled persistent volume
- LLM provider: `self_hosted_openai_compatible`

Recommended defaults:

- `POLICYPILOT_DECISION_MODE=local_llm_assisted`
- `POLICYPILOT_EVALUATION_DECISION_MODE=deterministic`
- `POLICYPILOT_LLM_PROVIDER=self_hosted_openai_compatible`
- `POLICYPILOT_LLM_BASE_URL=https://<internal-llm-endpoint>`
- `POLICYPILOT_LLM_MODEL=<approved-internal-model>`
- `POLICYPILOT_LLM_API_KEY=<service-token-if-required>`
- `POLICYPILOT_EXTERNAL_LLM_ENABLED=false`

## 3. Trust Boundary Rules

These rules stay locked in both deployment modes.

- policy corpus files do not leave controlled storage
- retrieved chunks are only sent to the configured local or self-hosted provider
- action draft generation is never sent to an external provider by default
- retrieval, citation binding, validation, approval, execution, and audit stay deterministic
- if LLM assistance fails, the system degrades to deterministic behavior instead of blocking the run

## 4. Runtime Configuration Matrix

The active configuration keys are defined in [backend/.env.example](../backend/.env.example).

### Required Core Keys

- `POLICYPILOT_FRONTEND_ORIGIN`
- `POLICYPILOT_STORAGE_DIR`
- `POLICYPILOT_EXECUTION_OUTPUT_DIR`
- `POLICYPILOT_SEED_DIR`
- `POLICYPILOT_EVALUATION_SUITE_PATH`
- `POLICYPILOT_DB_PATH`

### Inference Keys

- `POLICYPILOT_DECISION_MODE`
- `POLICYPILOT_EVALUATION_DECISION_MODE`
- `POLICYPILOT_LLM_PROVIDER`
- `POLICYPILOT_LLM_BASE_URL`
- `POLICYPILOT_LLM_MODEL`
- `POLICYPILOT_LLM_TIMEOUT_SECONDS`
- `POLICYPILOT_LLM_DECISION_SURFACES`
- `POLICYPILOT_EXTERNAL_LLM_ENABLED`
- `POLICYPILOT_LLM_API_KEY` if the self-hosted runtime requires auth

### Deprecated Compatibility Keys

These should not be used for new setups:

- `POLICYPILOT_OPENAI_MODEL`
- `POLICYPILOT_OPENAI_TIMEOUT_SECONDS`
- `OPENAI_API_KEY`

They remain only as compatibility fallbacks in the current config loader.

## 5. Local Development Checklist

1. Copy `backend/.env.example` into a local `.env` or export the same keys in the shell.
2. Keep `POLICYPILOT_LLM_PROVIDER=ollama_local`.
3. Start the local inference runtime on `POLICYPILOT_LLM_BASE_URL`.
4. Ensure the selected model exists locally.
5. Start the backend and frontend.
6. Run seed import.
7. Use the main workspace for end-user flow checks.
8. Use the evaluation view for deterministic baseline and local-LLM-assisted comparison.

Local dev verification should confirm:

- `/system/status` reports the expected deployment policy and provider
- question answering works without exposing provider selection to end users
- fallback is visible when the local runtime is unavailable
- evaluation history records provider mix and degraded counts

## 6. Self-Hosted Internal Deployment Checklist

1. Set `POLICYPILOT_LLM_PROVIDER=self_hosted_openai_compatible`.
2. Point `POLICYPILOT_LLM_BASE_URL` to the internal gateway or private inference endpoint.
3. Set `POLICYPILOT_LLM_MODEL` to the approved internal model id.
4. Provide `POLICYPILOT_LLM_API_KEY` only if the internal endpoint requires service auth.
5. Keep `POLICYPILOT_EXTERNAL_LLM_ENABLED=false`.
6. Mount persistent storage for:
   - SQLite database
   - evaluation artifacts
   - tool execution artifacts
7. Restrict network egress so the service cannot silently fall back to public providers.
8. Verify that operator evaluation mode remains available only in the evaluation view.

Self-hosted verification should confirm:

- `/system/status` reports `internal_only_local_first`
- the active provider is `self_hosted_openai_compatible`
- policy text never leaves the approved internal endpoint boundary
- degraded fallback continues to work if the internal inference service is unavailable

## 7. Decision Modes And Operator Policy

PolicyPilot distinguishes between:

- product run mode via `POLICYPILOT_DECISION_MODE`
- evaluation mode via `POLICYPILOT_EVALUATION_DECISION_MODE`

The recommended operating policy is:

- main product flow: `local_llm_assisted`
- evaluation baseline: `deterministic`
- comparison runs: operator-triggered `local_llm_assisted`

This keeps the product realistic while preserving a stable baseline for regression and portfolio comparison.

## 8. Fallback And Audit Expectations

Every run should preserve:

- `llm_provider`
- `llm_model`
- `decision_sources`
- `degraded_from_llm`
- `fallback_reason`

Every evaluation artifact should preserve:

- `requested_decision_mode`
- `provider_counts`
- `decision_source_counts`
- `degraded_run_count`

Fallback is a normal operating state, not a failure mode. The product should remain usable when the assisted runtime is down.

## 9. External Provider Policy

`external_openai_optional` remains in the codebase only as an optional adapter.

Operational rules:

- it is disabled by default
- it should not appear in the end-user workspace
- it should only be enabled after explicit operator intent
- it should not define the default product story or deployment path

For the portfolio narrative, local development and self-hosted internal deployment are the primary supported paths.

## 10. Recommended Next Ops Work

- capture screenshots for local dev and evaluation operator views
- document process startup commands for backend and frontend once the final developer scripts are fixed
- add a short incident note template for interpreting fallback spikes in evaluation history

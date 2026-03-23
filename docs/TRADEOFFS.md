# Portfolio Tradeoffs

Status: Draft v0.1  
Last Updated: 2026-03-19

## 1. Purpose

This document explains the main engineering tradeoffs behind PolicyPilot.

It is intended for portfolio walkthroughs, design reviews, and interview discussion.

The core question is not only what the product does, but why its current shape is a credible internal-agent MVP.

## 2. Local-First Inference

### Decision

PolicyPilot defaults to local or self-hosted inference instead of public external LLM APIs.

Primary paths:

- local development: `ollama_local`
- internal deployment: `self_hosted_openai_compatible`

External providers remain optional, operator-only, and disabled by default.

### Why This Was Chosen

- the product story is an internal policy agent for security-sensitive environments
- policy text, retrieved evidence, and draft generation are more credible when they stay inside a company-controlled boundary
- this matches how many real organizations evaluate internal AI tooling
- it makes the architecture easier to defend in a security or platform interview

### Benefits

- stronger trust boundary for policy evidence and draft generation
- better alignment with internal deployment and compliance expectations
- clearer product narrative than a public-API-first assistant
- easier explanation of why provider controls are hidden from end users

### Costs

- local model quality may be weaker than top hosted models
- developer setup is heavier than a single API key workflow
- runtime behavior can vary more across laptops or self-hosted clusters
- self-hosted inference operations become part of the product story

### Why This Is Still The Right MVP Choice

For PolicyPilot, trust and deployability matter more than maximum answer fluency.

The portfolio value is stronger when the system can explain:

- why evidence stays local,
- how the model can be swapped without changing product behavior,
- what happens when assisted inference is unavailable.

## 3. Deterministic Fallback

### Decision

Retrieval, citation binding, validation, approval, execution, and audit remain deterministic.  
LLM-assisted surfaces are optional and can degrade back to deterministic behavior.

The assisted surfaces are:

- `answer_composition`
- `parameter_extraction`
- `tool_routing`
- `proposal_drafting`

### Why This Was Chosen

- internal policy workflows need predictable failure behavior
- a blocked model call should not make the whole product unusable
- evaluation needs a stable baseline for comparison
- approval and audit logic should not depend on probabilistic output

### Benefits

- the product keeps working when the local or self-hosted model is unavailable
- baseline evaluation remains reproducible
- approval safety does not depend on model creativity
- fallbacks can be surfaced clearly in run metadata and evaluation history

### Costs

- deterministic answers are less fluent than fully generated answers
- extraction and routing quality may degrade when the LLM path is unavailable
- the codebase carries both deterministic and assisted logic paths
- product behavior is safer, but sometimes less polished

### Why This Is Still The Right MVP Choice

For a first internal-agent release, graceful degradation is more important than stylistic consistency.

The product can explain a bad day:

- model unavailable,
- deterministic fallback used,
- approval and audit still correct,
- run still reviewable.

That is a stronger internal-tool story than failing closed on every model outage.

## 4. Adapter Portability

### Decision

Tool execution is routed through a typed adapter contract instead of being hard-coded into approval logic.

Current adapters are file-backed mocks, but the contract is shaped for later internal integrations.

Reference: `docs/ADAPTER_CONTRACT.md`

### Why This Was Chosen

- approval, validation, and audit logic should remain stable when downstream systems change
- mock integrations are enough for an MVP, but the product should still look migration-ready
- internal systems often vary by company, team, or deployment environment

### Benefits

- execution logic is isolated behind a stable boundary
- mock adapters can be replaced incrementally
- artifacts remain inspectable even before real integrations exist
- the system is easier to explain as “integration-ready” without pretending live enterprise wiring already exists

### Costs

- more upfront structure than a simple inline mock execution branch
- extra request and response envelope mapping code
- current adapters still do not prove real downstream connectivity

### Why This Is Still The Right MVP Choice

This keeps the MVP honest.

PolicyPilot does not claim full enterprise integration, but it does show:

- where integration boundaries live,
- how approved payloads are handed off,
- how execution artifacts would survive adapter replacement.

That is the right amount of portability for a portfolio project.

## 5. What Was Intentionally Deferred

These were consciously not optimized yet:

- full live enterprise adapters
- strongest possible hosted-model answer quality
- production deployment hardening
- broad personal-assistant behavior outside policy workflows
- advanced multi-agent orchestration

This keeps the MVP narrow enough to remain believable.

## 6. Interview Framing

If asked why these choices were made, the shortest defensible answer is:

1. the product is an internal policy agent, so local-first inference is a better default than public API dependence
2. internal tools need predictable failure behavior, so deterministic fallback protects usability and auditability
3. enterprise integrations vary, so adapter portability matters more than pretending live connectors already exist

## 7. Final Position

PolicyPilot favors:

- trust boundary clarity over maximum model fluency
- graceful degradation over brittle model dependence
- stable integration boundaries over hard-coded mock shortcuts

That tradeoff set is what makes the project feel like a real internal AI agent product instead of only a demo chatbot.

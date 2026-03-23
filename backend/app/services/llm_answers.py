from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

from app.core.answer_modes import LLMDecisionSurface, LLMProvider
from app.core.config import get_settings
from app.schemas.questions import (
    ActionProposal,
    AnswerConfidence,
    AnswerStatus,
    Citation,
    RetrievedChunk,
)


@dataclass(frozen=True)
class LLMDecisionBundle:
    provider: LLMProvider
    model: str | None
    answer_text: str | None
    extracted_fields: dict[str, Any]
    tool_name: str | None
    draft_payload: dict[str, Any] | None


@dataclass(frozen=True)
class LLMDecisionAttempt:
    bundle: LLMDecisionBundle | None
    failure_reason: str | None


def resolve_configured_llm_provider() -> LLMProvider:
    settings = get_settings()
    provider = settings.llm_provider
    if provider == "external_openai_optional" and not settings.external_llm_enabled:
        return "none"
    return provider


def _build_evidence_block(
    citations: list[Citation],
    retrieved_chunks: list[RetrievedChunk],
) -> str:
    evidence_sections: list[str] = []

    for index, retrieved_chunk in enumerate(retrieved_chunks[:3], start=1):
        snippet = ""
        matching_citation = next(
            (
                citation
                for citation in citations
                if citation.chunk_id == retrieved_chunk.chunk_id
            ),
            None,
        )
        if matching_citation is not None:
            snippet = matching_citation.snippet

        evidence_sections.append(
            "\n".join(
                [
                    f"Evidence {index}",
                    f"Document: {retrieved_chunk.title}",
                    f"Section: {retrieved_chunk.section_title}",
                    (
                        f"Citation snippet: {snippet}"
                        if snippet
                        else "Citation snippet: not available"
                    ),
                    f"Retrieved text: {retrieved_chunk.text}",
                ]
            )
        )

    return "\n\n".join(evidence_sections)


def _build_action_context(action_proposal: ActionProposal | None) -> str:
    if action_proposal is None:
        return "No deterministic proposal was attached."

    return "\n".join(
        [
            f"Deterministic tool: {action_proposal.tool_name}",
            f"Deterministic reason: {action_proposal.reason}",
            f"Deterministic payload: {action_proposal.draft_payload}",
        ]
    )


def _build_conversation_context(
    conversation_messages: list[dict[str, str]] | None,
) -> str:
    if not conversation_messages:
        return "No previous conversation context."

    lines: list[str] = []
    for index, message in enumerate(conversation_messages, start=1):
        content = " ".join(message.get("content", "").split())
        if not content:
            continue
        lines.append(f"{index}. {message.get('role', 'unknown')}: {content}")

    return "\n".join(lines) if lines else "No previous conversation context."


def _decision_prompt(
    *,
    question: str,
    conversation_messages: list[dict[str, str]] | None,
    deterministic_answer: str,
    answer_status: AnswerStatus,
    confidence: AnswerConfidence,
    rationale: str,
    citations: list[Citation],
    retrieved_chunks: list[RetrievedChunk],
    action_proposal: ActionProposal | None,
    enabled_surfaces: tuple[LLMDecisionSurface, ...],
) -> str:
    requested_surfaces = ", ".join(enabled_surfaces) or "none"
    evidence_block = _build_evidence_block(citations, retrieved_chunks)
    allowed_tools = [
        "none",
        "create_helpdesk_ticket",
        "draft_email",
        "create_calendar_event",
        "create_checklist",
    ]

    return "\n\n".join(
        [
            "You are the company-controlled PolicyPilot local inference layer.",
            "Return only valid JSON. Do not include markdown fences.",
            (
                "Use only the question, deterministic answer, and cited evidence. "
                "Do not invent policy rules, fields, approvals, or tools."
            ),
            f"Enabled decision surfaces: {requested_surfaces}",
            f"Recent conversation context:\n{_build_conversation_context(conversation_messages)}",
            f"Question:\n{question}",
            f"Deterministic answer:\n{deterministic_answer}",
            (
                f"Answer status: {answer_status}\n"
                f"Confidence: {confidence}\n"
                f"Rationale: {rationale}"
            ),
            f"Deterministic proposal context:\n{_build_action_context(action_proposal)}",
            f"Allowed tools: {allowed_tools}",
            "Expected JSON shape:",
            json.dumps(
                {
                    "answer_text": "string or null",
                    "extracted_fields": {
                        "date": "YYYY-MM-DD or null",
                        "time_range": "HH:MM-HH:MM or null",
                        "attendees": ["email-or-alias"],
                        "device_label": "string or null",
                        "location_hint": "string or null",
                        "time_hint": "string or null",
                        "sensitivity_hint": "string or null",
                        "reimbursement_amount": "$123 or null",
                        "expense_item": "string or null",
                        "checklist_items": ["string"],
                    },
                    "routing": {
                        "tool_name": "one of allowed tools",
                    },
                    "proposal": {
                        "draft_payload": {
                            "arbitrary": "tool specific payload"
                        }
                    },
                },
                indent=2,
            ),
            f"Policy evidence:\n{evidence_block}",
        ]
    )


def _parse_response_text(
    response_text: str,
    provider: LLMProvider,
    model: str | None,
) -> LLMDecisionAttempt:
    try:
        payload = json.loads(response_text)
    except json.JSONDecodeError:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="invalid_json_response",
        )

    extracted_fields = payload.get("extracted_fields")
    if not isinstance(extracted_fields, dict):
        extracted_fields = {}

    routing_payload = payload.get("routing")
    tool_name = None
    if isinstance(routing_payload, dict):
        raw_tool_name = routing_payload.get("tool_name")
        if isinstance(raw_tool_name, str) and raw_tool_name.strip():
            tool_name = raw_tool_name.strip()

    proposal_payload = payload.get("proposal")
    draft_payload = None
    if isinstance(proposal_payload, dict):
        raw_draft_payload = proposal_payload.get("draft_payload")
        if isinstance(raw_draft_payload, dict):
            draft_payload = raw_draft_payload

    answer_text = payload.get("answer_text")
    normalized_answer = None
    if isinstance(answer_text, str):
        collapsed = " ".join(answer_text.split())
        normalized_answer = collapsed or None

    return LLMDecisionAttempt(
        bundle=LLMDecisionBundle(
            provider=provider,
            model=model,
            answer_text=normalized_answer,
            extracted_fields=extracted_fields,
            tool_name=tool_name,
            draft_payload=draft_payload,
        ),
        failure_reason=None,
    )


def _extract_ollama_response_text(raw_payload: dict[str, Any]) -> str | None:
    response_text = raw_payload.get("response")
    if isinstance(response_text, str) and response_text.strip():
        return response_text

    # Some reasoning-capable local models place the JSON payload in `thinking`
    # when JSON mode is enabled and leave `response` empty.
    thinking_text = raw_payload.get("thinking")
    if isinstance(thinking_text, str) and thinking_text.strip():
        return thinking_text

    return None


def _call_ollama_local(prompt: str) -> LLMDecisionAttempt:
    settings = get_settings()
    base_url = (settings.llm_base_url or "http://localhost:11434").rstrip("/")
    request_payload = json.dumps(
        {
            "model": settings.llm_model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }
    ).encode("utf-8")
    request = urllib_request.Request(
        f"{base_url}/api/generate",
        data=request_payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib_request.urlopen(  # noqa: S310
            request,
            timeout=settings.llm_timeout_seconds,
        ) as response:
            raw_payload = json.loads(response.read().decode("utf-8"))
    except urllib_error.HTTPError as exc:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason=f"provider_http_error:{exc.code}",
        )
    except (urllib_error.URLError, TimeoutError):
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_unreachable",
        )
    except json.JSONDecodeError:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_invalid_response",
        )

    response_text = _extract_ollama_response_text(raw_payload)
    if response_text is None:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_empty_response",
        )

    return _parse_response_text(
        response_text=response_text,
        provider="ollama_local",
        model=str(raw_payload.get("model") or settings.llm_model),
    )


def _call_openai_compatible(
    *,
    provider: LLMProvider,
    prompt: str,
) -> LLMDecisionAttempt:
    settings = get_settings()
    if provider == "external_openai_optional" and not settings.external_llm_enabled:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="external_provider_disabled",
        )

    if provider == "self_hosted_openai_compatible" and not settings.llm_base_url:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="missing_base_url",
        )

    try:
        from openai import OpenAI
    except ImportError:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_sdk_missing",
        )

    client = OpenAI(
        api_key=settings.llm_api_key or "internal-local-key",
        base_url=settings.llm_base_url if provider != "external_openai_optional" else None,
        timeout=settings.llm_timeout_seconds,
    )

    try:
        response = client.responses.create(
            model=settings.llm_model,
            input=prompt,
            max_output_tokens=700,
            store=False,
        )
    except Exception:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_request_failed",
        )

    response_text = " ".join(getattr(response, "output_text", "").split())
    if not response_text:
        return LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_empty_response",
        )

    return _parse_response_text(
        response_text=response_text,
        provider=provider,
        model=str(getattr(response, "model", settings.llm_model)),
    )


def generate_llm_decision_bundle(
    *,
    question: str,
    conversation_messages: list[dict[str, str]] | None,
    deterministic_answer: str,
    answer_status: AnswerStatus,
    confidence: AnswerConfidence,
    rationale: str,
    citations: list[Citation],
    retrieved_chunks: list[RetrievedChunk],
    action_proposal: ActionProposal | None,
    enabled_surfaces: tuple[LLMDecisionSurface, ...],
) -> LLMDecisionAttempt:
    if answer_status == "unsupported" or not enabled_surfaces:
        return LLMDecisionAttempt(bundle=None, failure_reason="llm_not_requested")

    provider = resolve_configured_llm_provider()
    if provider == "none":
        return LLMDecisionAttempt(bundle=None, failure_reason="provider_not_enabled")

    prompt = _decision_prompt(
        question=question,
        conversation_messages=conversation_messages,
        deterministic_answer=deterministic_answer,
        answer_status=answer_status,
        confidence=confidence,
        rationale=rationale,
        citations=citations,
        retrieved_chunks=retrieved_chunks,
        action_proposal=action_proposal,
        enabled_surfaces=enabled_surfaces,
    )

    if provider == "ollama_local":
        return _call_ollama_local(prompt)
    if provider in {"self_hosted_openai_compatible", "external_openai_optional"}:
        return _call_openai_compatible(provider=provider, prompt=prompt)

    return LLMDecisionAttempt(bundle=None, failure_reason="unsupported_provider")

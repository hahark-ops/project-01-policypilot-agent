from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.answer_modes import DecisionMode
from app.schemas.evaluations import (
    EvaluationCaseResult,
    EvaluationMetadata,
    EvaluationRunResponse,
    EvaluationRunSummary,
    EvaluationRunsResponse,
    EvaluationSummary,
)
from app.services.questions import generate_answer
from app.services.retrieval import tokenize
from app.services.system_status import get_system_status


def _iso_timestamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_suite() -> dict[str, Any]:
    settings = get_settings()
    suite_path = settings.evaluation_suite_path
    if not suite_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evaluation suite was not found at {suite_path}.",
        )
    return json.loads(suite_path.read_text(encoding="utf-8"))


def _artifact_path_for_evaluation_id(evaluation_id: str) -> Path:
    settings = get_settings()
    return settings.evaluation_output_dir / f"{evaluation_id}.json"


def _build_run_response_from_payload(
    *,
    payload: dict[str, Any],
    artifact_path: Path,
    evaluation_id: str,
) -> EvaluationRunResponse:
    return EvaluationRunResponse(
        evaluation_id=evaluation_id,
        suite_id=payload["suite_id"],
        description=payload["description"],
        generated_at=payload["generated_at"],
        artifact_path=str(Path(artifact_path).resolve()),
        summary=EvaluationSummary.model_validate(payload["summary"]),
        metadata=_build_metadata_from_payload(payload),
        cases=[
            EvaluationCaseResult.model_validate(case_payload)
            for case_payload in payload["cases"]
        ],
    )


def _build_run_summary_from_payload(
    *,
    payload: dict[str, Any],
    artifact_path: Path,
    evaluation_id: str,
) -> EvaluationRunSummary:
    return EvaluationRunSummary(
        evaluation_id=evaluation_id,
        suite_id=payload["suite_id"],
        description=payload["description"],
        generated_at=payload["generated_at"],
        artifact_path=str(Path(artifact_path).resolve()),
        summary=EvaluationSummary.model_validate(payload["summary"]),
        metadata=_build_metadata_from_payload(payload),
    )


def _build_metadata_from_payload(payload: dict[str, Any]) -> EvaluationMetadata:
    case_payloads = payload.get("cases", [])
    failed_case_ids = [
        case_payload["case_id"]
        for case_payload in case_payloads
        if not case_payload.get("passed", False)
    ]
    answer_status_counts: dict[str, int] = {}
    actual_tool_counts: dict[str, int] = {}
    answer_mode_counts: dict[str, int] = {}
    provider_counts: dict[str, int] = {}
    decision_source_counts: dict[str, dict[str, int]] = {
        "answer": {},
        "extraction": {},
        "routing": {},
        "proposal": {},
    }
    degraded_run_count = 0
    for case_payload in case_payloads:
        answer_status = str(case_payload.get("answer_status", "unknown"))
        actual_tool = str(case_payload.get("actual_tool", "none"))
        answer_mode = str(case_payload.get("answer_mode", "deterministic"))
        llm_provider = str(case_payload.get("llm_provider", "none"))
        decision_sources = case_payload.get("decision_sources") or {}
        answer_status_counts[answer_status] = answer_status_counts.get(answer_status, 0) + 1
        actual_tool_counts[actual_tool] = actual_tool_counts.get(actual_tool, 0) + 1
        answer_mode_counts[answer_mode] = answer_mode_counts.get(answer_mode, 0) + 1
        provider_counts[llm_provider] = provider_counts.get(llm_provider, 0) + 1
        if case_payload.get("degraded_from_llm", False):
            degraded_run_count += 1
        for surface_name in ("answer", "extraction", "routing", "proposal"):
            surface_source = str(
                decision_sources.get(surface_name, "deterministic")
            )
            counts = decision_source_counts.setdefault(surface_name, {})
            counts[surface_source] = counts.get(surface_source, 0) + 1

    raw_metadata = payload.get("metadata")
    if raw_metadata is not None:
        requested_answer_mode = raw_metadata.get(
            "requested_answer_mode",
            "deterministic",
        )
        requested_decision_mode = raw_metadata.get("requested_decision_mode")
        if requested_decision_mode is None:
            requested_decision_mode = (
                "local_llm_assisted"
                if requested_answer_mode in {"auto", "llm"}
                else "deterministic"
            )
        merged_metadata = {
            "duration_ms": raw_metadata.get("duration_ms", 0),
            "requested_answer_mode": requested_answer_mode,
            "requested_decision_mode": requested_decision_mode,
            "failed_case_ids": raw_metadata.get("failed_case_ids", failed_case_ids),
            "answer_status_counts": raw_metadata.get(
                "answer_status_counts",
                answer_status_counts,
            ),
            "answer_mode_counts": raw_metadata.get(
                "answer_mode_counts",
                answer_mode_counts or {"deterministic": len(case_payloads)},
            ),
            "provider_counts": raw_metadata.get(
                "provider_counts",
                provider_counts or {"none": len(case_payloads)},
            ),
            "decision_source_counts": raw_metadata.get(
                "decision_source_counts",
                decision_source_counts,
            ),
            "degraded_run_count": raw_metadata.get(
                "degraded_run_count",
                degraded_run_count,
            ),
            "actual_tool_counts": raw_metadata.get(
                "actual_tool_counts",
                actual_tool_counts,
            ),
            "corpus_snapshot": raw_metadata.get(
                "corpus_snapshot",
                {
                    "document_count": 0,
                    "chunk_count": 0,
                },
            ),
        }
        return EvaluationMetadata.model_validate(merged_metadata)

    return EvaluationMetadata(
        duration_ms=0,
        requested_answer_mode="deterministic",
        requested_decision_mode="deterministic",
        failed_case_ids=failed_case_ids,
        answer_status_counts=answer_status_counts,
        answer_mode_counts=answer_mode_counts or {"deterministic": len(case_payloads)},
        provider_counts=provider_counts or {"none": len(case_payloads)},
        decision_source_counts=decision_source_counts,
        degraded_run_count=degraded_run_count,
        actual_tool_counts=actual_tool_counts,
        corpus_snapshot={
            "document_count": 0,
            "chunk_count": 0,
        },
    )


def _fact_matches_context(fact: str, context: str) -> bool:
    fact_tokens = set(tokenize(fact))
    if not fact_tokens:
        return True
    context_tokens = set(tokenize(context))
    overlap_ratio = len(fact_tokens & context_tokens) / len(fact_tokens)
    return overlap_ratio >= 0.66


def _match_answer_facts(
    answer: str,
    citation_snippets: list[str],
    expected_facts: list[str],
) -> tuple[list[str], list[str]]:
    combined_context = " ".join([answer, *citation_snippets])
    hits = [fact for fact in expected_facts if _fact_matches_context(fact, combined_context)]
    misses = [fact for fact in expected_facts if fact not in hits]
    return hits, misses


def _check_payload_assertions(
    actual_payload: dict[str, Any] | None,
    expected_assertions: dict[str, Any],
) -> tuple[bool, list[str]]:
    if not expected_assertions:
        return True, []
    if actual_payload is None:
        return False, ["No action payload was returned."]

    failures: list[str] = []
    for key, expected_value in expected_assertions.items():
        actual_value = actual_payload.get(key)
        if actual_value != expected_value:
            failures.append(
                f"{key}: expected {expected_value!r}, got {actual_value!r}"
            )
    return not failures, failures


def list_evaluation_runs() -> EvaluationRunsResponse:
    settings = get_settings()
    runs: list[EvaluationRunSummary] = []

    for artifact_path in settings.evaluation_output_dir.glob("*.json"):
        try:
            payload = json.loads(artifact_path.read_text(encoding="utf-8"))
            runs.append(
                _build_run_summary_from_payload(
                    payload=payload,
                    artifact_path=artifact_path,
                    evaluation_id=artifact_path.stem,
                )
            )
        except (json.JSONDecodeError, KeyError, ValueError):
            continue

    runs.sort(key=lambda run: run.generated_at, reverse=True)
    return EvaluationRunsResponse(total=len(runs), runs=runs)


def get_evaluation_run(evaluation_id: str) -> EvaluationRunResponse:
    artifact_path = _artifact_path_for_evaluation_id(evaluation_id)
    if not artifact_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evaluation run {evaluation_id} was not found.",
        )

    try:
        payload = json.loads(artifact_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation artifact {evaluation_id} is unreadable.",
        ) from exc

    return _build_run_response_from_payload(
        payload=payload,
        artifact_path=artifact_path,
        evaluation_id=evaluation_id,
    )


def run_evaluation_suite(
    requested_decision_mode: DecisionMode | None = None,
) -> EvaluationRunResponse:
    system_status = get_system_status()
    if system_status.status != "ready":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Policy corpus is not ready. Import the seed corpus before running evaluations.",
        )

    started_at = perf_counter()
    suite = _load_suite()
    case_results: list[EvaluationCaseResult] = []
    retrieval_hits = 0
    citation_hits = 0
    tool_matches = 0
    total_expected_facts = 0
    total_hit_facts = 0
    answer_status_counts: dict[str, int] = {}
    answer_mode_counts: dict[str, int] = {}
    provider_counts: dict[str, int] = {}
    decision_source_counts: dict[str, dict[str, int]] = {
        "answer": {},
        "extraction": {},
        "routing": {},
        "proposal": {},
    }
    degraded_run_count = 0
    actual_tool_counts: dict[str, int] = {}
    failed_case_ids: list[str] = []
    resolved_decision_mode = (
        requested_decision_mode or get_settings().evaluation_decision_mode
    )

    for case in suite["cases"]:
        generated = generate_answer(
            case["question"],
            requested_decision_mode=resolved_decision_mode,
        )
        actual_documents = sorted({citation.document_id for citation in generated.citations})
        expected_documents = case["expected_documents"]

        retrieval_hit = (
            set(expected_documents).issubset(actual_documents)
            if expected_documents
            else generated.answer_status == "unsupported"
        )
        citation_hit = (
            bool(generated.citations)
            if expected_documents
            else len(generated.citations) == 0
        )

        answer_fact_hits, missing_answer_facts = _match_answer_facts(
            generated.answer_text,
            [citation.snippet for citation in generated.citations],
            case["expected_answer_facts"],
        )
        total_expected_facts += len(case["expected_answer_facts"])
        total_hit_facts += len(answer_fact_hits)

        actual_tool = (
            generated.action_proposal.tool_name if generated.action_proposal is not None else "none"
        )
        answer_status_counts[generated.answer_status] = (
            answer_status_counts.get(generated.answer_status, 0) + 1
        )
        answer_mode_counts[generated.answer_mode] = (
            answer_mode_counts.get(generated.answer_mode, 0) + 1
        )
        provider_counts[generated.llm_provider] = (
            provider_counts.get(generated.llm_provider, 0) + 1
        )
        for surface_name in ("answer", "extraction", "routing", "proposal"):
            source_name = getattr(generated.decision_sources, surface_name)
            counts = decision_source_counts.setdefault(surface_name, {})
            counts[source_name] = counts.get(source_name, 0) + 1
        if generated.degraded_from_llm:
            degraded_run_count += 1
        actual_tool_counts[actual_tool] = actual_tool_counts.get(actual_tool, 0) + 1
        tool_match = actual_tool == case["expected_tool"]
        payload_passed, payload_failures = _check_payload_assertions(
            generated.action_proposal.draft_payload if generated.action_proposal else None,
            case.get("expected_payload_assertions", {}),
        )

        passed = retrieval_hit and citation_hit and tool_match and not missing_answer_facts and payload_passed
        if not passed:
            failed_case_ids.append(case["case_id"])
        if retrieval_hit:
            retrieval_hits += 1
        if citation_hit:
            citation_hits += 1
        if tool_match:
            tool_matches += 1

        case_results.append(
            EvaluationCaseResult(
                case_id=case["case_id"],
                question=case["question"],
                passed=passed,
                answer_status=generated.answer_status,
                confidence=generated.confidence,
                answer_mode=generated.answer_mode,
                llm_provider=generated.llm_provider,
                decision_sources=generated.decision_sources,
                degraded_from_llm=generated.degraded_from_llm,
                fallback_reason=generated.fallback_reason,
                expected_tool=case["expected_tool"],
                actual_tool=actual_tool,
                expected_documents=expected_documents,
                actual_documents=actual_documents,
                retrieval_hit=retrieval_hit,
                citation_hit=citation_hit,
                answer_fact_hits=answer_fact_hits,
                missing_answer_facts=missing_answer_facts,
                payload_assertions_passed=payload_passed,
                payload_assertion_failures=payload_failures,
            )
        )

    total_cases = len(case_results)
    passed_cases = sum(1 for case_result in case_results if case_result.passed)
    summary = EvaluationSummary(
        total_cases=total_cases,
        passed_cases=passed_cases,
        failed_cases=total_cases - passed_cases,
        retrieval_hit_rate=round(retrieval_hits / total_cases, 3) if total_cases else 0.0,
        citation_hit_rate=round(citation_hits / total_cases, 3) if total_cases else 0.0,
        tool_match_rate=round(tool_matches / total_cases, 3) if total_cases else 0.0,
        answer_fact_rate=(
            round(total_hit_facts / total_expected_facts, 3)
            if total_expected_facts
            else 1.0
        ),
    )

    settings = get_settings()
    generated_at = _iso_timestamp()
    timestamp = generated_at.replace(":", "-")
    evaluation_id = f"{suite['suite_id']}_{timestamp}"
    artifact_path = settings.evaluation_output_dir / f"{evaluation_id}.json"
    metadata = EvaluationMetadata(
        duration_ms=int((perf_counter() - started_at) * 1000),
        requested_answer_mode=generated.requested_answer_mode
        if case_results
        else "deterministic",
        requested_decision_mode=resolved_decision_mode,
        failed_case_ids=failed_case_ids,
        answer_status_counts=dict(sorted(answer_status_counts.items())),
        answer_mode_counts=dict(sorted(answer_mode_counts.items())),
        provider_counts=dict(sorted(provider_counts.items())),
        decision_source_counts={
            surface_name: dict(sorted(counts.items()))
            for surface_name, counts in decision_source_counts.items()
        },
        degraded_run_count=degraded_run_count,
        actual_tool_counts=dict(sorted(actual_tool_counts.items())),
        corpus_snapshot={
            "document_count": system_status.document_count,
            "chunk_count": system_status.chunk_count,
        },
    )
    artifact_payload = {
        "suite_id": suite["suite_id"],
        "description": suite["description"],
        "generated_at": generated_at,
        "summary": summary.model_dump(),
        "metadata": metadata.model_dump(),
        "cases": [case_result.model_dump() for case_result in case_results],
    }
    artifact_path.write_text(
        json.dumps(artifact_payload, indent=2),
        encoding="utf-8",
    )

    return _build_run_response_from_payload(
        payload=artifact_payload,
        artifact_path=artifact_path,
        evaluation_id=evaluation_id,
    )

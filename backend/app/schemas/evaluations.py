from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.answer_modes import AnswerMode, ConfiguredAnswerMode, DecisionMode
from app.schemas.questions import DecisionSources


class EvaluationRunRequest(BaseModel):
    suite_id: str | None = None
    requested_decision_mode: DecisionMode | None = None


class EvaluationCaseResult(BaseModel):
    case_id: str
    question: str
    passed: bool
    answer_status: str
    confidence: str
    answer_mode: AnswerMode = "deterministic"
    llm_provider: str = "none"
    decision_sources: DecisionSources = Field(
        default_factory=lambda: DecisionSources(
            answer="deterministic",
            extraction="deterministic",
            routing="deterministic",
            proposal="deterministic",
        )
    )
    degraded_from_llm: bool = False
    fallback_reason: str | None = None
    expected_tool: str
    actual_tool: str
    expected_documents: list[str]
    actual_documents: list[str]
    retrieval_hit: bool
    citation_hit: bool
    answer_fact_hits: list[str]
    missing_answer_facts: list[str]
    payload_assertions_passed: bool
    payload_assertion_failures: list[str]


class EvaluationSummary(BaseModel):
    total_cases: int
    passed_cases: int
    failed_cases: int
    retrieval_hit_rate: float
    citation_hit_rate: float
    tool_match_rate: float
    answer_fact_rate: float


class EvaluationCorpusSnapshot(BaseModel):
    document_count: int
    chunk_count: int


class EvaluationMetadata(BaseModel):
    duration_ms: int
    requested_answer_mode: ConfiguredAnswerMode
    requested_decision_mode: DecisionMode = "deterministic"
    failed_case_ids: list[str]
    answer_status_counts: dict[str, int]
    answer_mode_counts: dict[AnswerMode, int]
    provider_counts: dict[str, int] = Field(default_factory=dict)
    decision_source_counts: dict[str, dict[str, int]] = Field(default_factory=dict)
    degraded_run_count: int = 0
    actual_tool_counts: dict[str, int]
    corpus_snapshot: EvaluationCorpusSnapshot


class EvaluationRunSummary(BaseModel):
    evaluation_id: str
    suite_id: str
    description: str
    generated_at: str
    artifact_path: str
    summary: EvaluationSummary
    metadata: EvaluationMetadata


class EvaluationRunsResponse(BaseModel):
    total: int
    runs: list[EvaluationRunSummary]


class EvaluationRunResponse(EvaluationRunSummary):
    cases: list[EvaluationCaseResult]

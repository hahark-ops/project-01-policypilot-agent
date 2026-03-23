from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.core.answer_modes import (
    AnswerMode,
    ConfiguredAnswerMode,
    LLMDecisionSource,
    LLMProvider,
)


AnswerStatus = Literal["answered", "partially_answered", "unsupported"]
AnswerConfidence = Literal["high", "medium", "low"]
ProposalFieldSource = Literal["default", "extracted", "mixed", "user_edited"]
ProposalStatus = Literal[
    "no_action",
    "action_draft",
    "action_editing",
    "action_validation_error",
    "approval_pending",
    "rejected",
    "approved",
    "executed",
    "execution_failed",
]
ExecutionStatus = Literal["not_started", "succeeded", "failed"]


class Citation(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    section_title: str
    snippet: str
    source_path: str
    score: float


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    section_title: str
    text: str
    source_path: str
    score: float


class ActionProposal(BaseModel):
    proposal_id: str
    status: ProposalStatus
    tool_name: str
    reason: str
    draft_payload: dict[str, Any]
    draft_field_sources: dict[str, ProposalFieldSource] = Field(default_factory=dict)
    draft_list_item_sources: dict[str, list[ProposalFieldSource]] = Field(
        default_factory=dict
    )
    proposal_revision: int


class ProposalRevisionRecord(BaseModel):
    proposal_revision: int
    draft_payload: dict[str, Any]
    draft_field_sources: dict[str, ProposalFieldSource] = Field(default_factory=dict)
    draft_list_item_sources: dict[str, list[ProposalFieldSource]] = Field(
        default_factory=dict
    )
    saved_at: str
    status: ProposalStatus


class ApprovedPayloadSnapshot(BaseModel):
    proposal_id: str
    proposal_revision: int
    tool_name: str
    reason: str
    draft_payload: dict[str, Any]
    draft_field_sources: dict[str, ProposalFieldSource] = Field(default_factory=dict)
    draft_list_item_sources: dict[str, list[ProposalFieldSource]] = Field(
        default_factory=dict
    )
    approved_at: str


class ExecutionResult(BaseModel):
    status: Literal["succeeded", "failed"]
    summary: str
    output: dict[str, Any]


class DecisionSources(BaseModel):
    answer: LLMDecisionSource
    extraction: LLMDecisionSource
    routing: LLMDecisionSource
    proposal: LLMDecisionSource


class SupportCard(BaseModel):
    kind: Literal["system_integration_required"]
    title: str
    system_name: str
    body: str
    bullets: list[str] = Field(default_factory=list)
    cta_label: str | None = None


class QuestionAskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)
    answer_mode: ConfiguredAnswerMode | None = None

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 5:
            raise ValueError("Question must be at least 5 characters after trimming.")
        return normalized


class QuestionAskResponse(BaseModel):
    run_id: str
    answer: str
    status: AnswerStatus
    confidence: AnswerConfidence
    answer_mode: AnswerMode
    requested_answer_mode: ConfiguredAnswerMode
    llm_provider: LLMProvider
    llm_model: str | None = None
    decision_sources: DecisionSources
    degraded_from_llm: bool
    fallback_reason: str | None = None
    support_card: SupportCard | None = None
    citations: list[Citation]
    action_proposal: ActionProposal | None = None
    latency_ms: int
    created_at: str
    answered_at: str


class RunDetailResponse(BaseModel):
    run_id: str
    session_id: str | None = None
    user_message_id: str | None = None
    assistant_message_id: str | None = None
    turn_index: int = 1
    question: str
    answer: str
    status: AnswerStatus
    confidence: AnswerConfidence
    answer_mode: AnswerMode
    requested_answer_mode: ConfiguredAnswerMode
    llm_provider: LLMProvider
    llm_model: str | None = None
    decision_sources: DecisionSources
    degraded_from_llm: bool
    fallback_reason: str | None = None
    support_card: SupportCard | None = None
    answer_rationale: str
    citations: list[Citation]
    retrieved_chunks: list[RetrievedChunk]
    action_proposal: ActionProposal | None = None
    proposal_revision_history: list[ProposalRevisionRecord]
    approved_payload_snapshot: ApprovedPayloadSnapshot | None = None
    proposal_status: ProposalStatus
    execution_status: ExecutionStatus
    execution_result: ExecutionResult | None = None
    latency_ms: int
    created_at: str
    answered_at: str
    proposal_created_at: str | None = None
    proposal_updated_at: str | None = None
    approved_at: str | None = None
    rejected_at: str | None = None
    executed_at: str | None = None


class RunSummary(BaseModel):
    run_id: str
    session_id: str | None = None
    question_excerpt: str
    answer_status: AnswerStatus
    confidence: AnswerConfidence
    answer_mode: AnswerMode
    requested_answer_mode: ConfiguredAnswerMode
    llm_provider: LLMProvider
    llm_model: str | None = None
    decision_sources: DecisionSources
    degraded_from_llm: bool
    fallback_reason: str | None = None
    citation_count: int
    proposal_status: ProposalStatus
    execution_status: ExecutionStatus
    created_at: str


class RunsListResponse(BaseModel):
    total: int
    runs: list[RunSummary]


class ActionDraftUpdateRequest(BaseModel):
    draft_payload: dict[str, Any]


class ActionApprovalRequest(BaseModel):
    proposal_revision: int = Field(ge=1)

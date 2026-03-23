from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.questions import (
    AnswerConfidence,
    AnswerStatus,
    Citation,
    DecisionSources,
    ProposalStatus,
    RunDetailResponse,
    SupportCard,
)


SessionStatus = Literal["active", "archived"]
MessageRole = Literal["user", "assistant"]
ExecutionStatus = Literal["not_started", "succeeded", "failed"]


class SessionMessageRunSummary(BaseModel):
    run_id: str
    answer_status: AnswerStatus
    confidence: AnswerConfidence
    proposal_status: ProposalStatus
    execution_status: ExecutionStatus
    llm_provider: str
    decision_sources: DecisionSources
    degraded_from_llm: bool
    fallback_reason: str | None = None
    tool_name: str | None = None
    answered_at: str


class SessionMessage(BaseModel):
    message_id: str
    session_id: str
    role: MessageRole
    content: str
    run_id: str | None = None
    run_summary: SessionMessageRunSummary | None = None
    citations: list[Citation] = Field(default_factory=list)
    support_card: SupportCard | None = None
    created_at: str


class SessionSummary(BaseModel):
    session_id: str
    title: str
    status: SessionStatus
    last_message_excerpt: str
    last_message_at: str
    last_run_id: str | None = None
    last_status: AnswerStatus | None = None
    last_proposal_status: ProposalStatus | None = None
    turn_count: int
    created_at: str
    updated_at: str


class SessionDetailResponse(BaseModel):
    session_id: str
    title: str
    status: SessionStatus
    created_at: str
    updated_at: str
    last_message_at: str
    selected_message_id: str | None = None
    messages: list[SessionMessage]


class CreateSessionResponse(BaseModel):
    session: SessionDetailResponse


class PostSessionMessageRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 5:
            raise ValueError("Question must be at least 5 characters after trimming.")
        return normalized


class PostSessionMessageResponse(BaseModel):
    session_id: str
    session_summary: SessionSummary
    user_message: SessionMessage
    assistant_message: SessionMessage
    run: RunDetailResponse | None = None


class SessionsListResponse(BaseModel):
    total: int
    sessions: list[SessionSummary]

from __future__ import annotations

from pydantic import BaseModel

from app.core.answer_modes import DecisionMode, LLMDecisionSurface, LLMProvider


class SystemStatusResponse(BaseModel):
    status: str
    message: str
    document_count: int
    chunk_count: int
    seed_path: str
    storage_path: str
    last_imported_at: str | None = None
    deployment_policy: str
    decision_mode: DecisionMode
    evaluation_decision_mode: DecisionMode
    llm_provider: LLMProvider
    llm_model: str | None = None
    llm_decision_surfaces: list[LLMDecisionSurface]
    external_llm_enabled: bool

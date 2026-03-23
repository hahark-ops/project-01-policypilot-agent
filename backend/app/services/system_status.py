from __future__ import annotations

from app.core.config import get_settings
from app.repositories.document_repository import (
    count_chunks,
    count_documents,
    last_imported_at,
)
from app.schemas.system import SystemStatusResponse
from app.services.llm_answers import resolve_configured_llm_provider


def get_system_status() -> SystemStatusResponse:
    settings = get_settings()
    document_count = count_documents()
    chunk_count = count_chunks()

    if settings.import_lock_path.exists():
        status = "seed_import_running"
        message = "Seed corpus import is currently running."
    elif document_count == 0:
        status = "system_not_ready"
        message = "Seed corpus has not been imported yet."
    else:
        status = "ready"
        message = "Policy corpus is ready for retrieval."

    return SystemStatusResponse(
        status=status,
        message=message,
        document_count=document_count,
        chunk_count=chunk_count,
        seed_path=str(settings.seed_dir),
        storage_path=str(settings.storage_dir),
        last_imported_at=last_imported_at(),
        deployment_policy="internal_only_local_first",
        decision_mode=settings.decision_mode,
        evaluation_decision_mode=settings.evaluation_decision_mode,
        llm_provider=resolve_configured_llm_provider(),
        llm_model=settings.llm_model,
        llm_decision_surfaces=list(settings.llm_decision_surfaces),
        external_llm_enabled=settings.external_llm_enabled,
    )

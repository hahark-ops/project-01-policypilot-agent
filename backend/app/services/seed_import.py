from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import get_settings
from app.repositories.document_repository import replace_seed_snapshot
from app.schemas.seed import SeedImportResponse
from app.services.corpus import parse_seed_directory


def import_seed_corpus() -> SeedImportResponse:
    settings = get_settings()
    imported_at = datetime.now(timezone.utc).isoformat()
    settings.import_lock_path.parent.mkdir(parents=True, exist_ok=True)
    settings.import_lock_path.write_text(imported_at, encoding="utf-8")

    try:
        documents, chunks = parse_seed_directory(settings.seed_dir)
        replace_seed_snapshot(
            documents=[
                {
                    "document_id": document.document_id,
                    "title": document.title,
                    "category": document.category,
                    "version": document.version,
                    "effective_date": document.effective_date,
                    "source_path": document.source_path,
                    "source_format": document.source_format,
                    "chunk_count": document.chunk_count,
                    "imported_at": imported_at,
                }
                for document in documents
            ],
            chunks=[
                {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "section_title": chunk.section_title,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                    "token_count": chunk.token_count,
                }
                for chunk in chunks
            ],
        )
    finally:
        settings.import_lock_path.unlink(missing_ok=True)

    return SeedImportResponse(
        status="ready",
        imported_documents=len(documents),
        imported_chunks=len(chunks),
        imported_at=imported_at,
        seed_path=str(settings.seed_dir),
        document_ids=[document.document_id for document in documents],
    )

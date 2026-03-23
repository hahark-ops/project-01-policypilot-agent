from __future__ import annotations

from pydantic import BaseModel


class DocumentSummary(BaseModel):
    document_id: str
    title: str
    category: str
    version: str
    effective_date: str | None = None
    source_path: str
    source_format: str
    chunk_count: int
    imported_at: str


class DocumentsListResponse(BaseModel):
    total: int
    documents: list[DocumentSummary]

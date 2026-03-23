from __future__ import annotations

from pydantic import BaseModel


class SeedImportResponse(BaseModel):
    status: str
    imported_documents: int
    imported_chunks: int
    imported_at: str
    seed_path: str
    document_ids: list[str]

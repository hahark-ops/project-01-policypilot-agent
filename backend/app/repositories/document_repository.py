from __future__ import annotations

from collections.abc import Iterable

from app.core.database import get_connection
from app.schemas.documents import DocumentSummary


def replace_seed_snapshot(
    documents: Iterable[dict[str, object]],
    chunks: Iterable[dict[str, object]],
) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM chunks")
        connection.execute("DELETE FROM documents")
        connection.executemany(
            """
            INSERT INTO documents (
                document_id,
                title,
                category,
                version,
                effective_date,
                source_path,
                source_format,
                chunk_count,
                imported_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    document["document_id"],
                    document["title"],
                    document["category"],
                    document["version"],
                    document["effective_date"],
                    document["source_path"],
                    document["source_format"],
                    document["chunk_count"],
                    document["imported_at"],
                )
                for document in documents
            ],
        )
        connection.executemany(
            """
            INSERT INTO chunks (
                chunk_id,
                document_id,
                section_title,
                chunk_index,
                text,
                token_count
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    chunk["chunk_id"],
                    chunk["document_id"],
                    chunk["section_title"],
                    chunk["chunk_index"],
                    chunk["text"],
                    chunk["token_count"],
                )
                for chunk in chunks
            ],
        )


def list_documents() -> list[DocumentSummary]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                document_id,
                title,
                category,
                version,
                effective_date,
                source_path,
                source_format,
                chunk_count,
                imported_at
            FROM documents
            ORDER BY title ASC
            """
        ).fetchall()

    return [DocumentSummary.model_validate(dict(row)) for row in rows]


def count_documents() -> int:
    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM documents").fetchone()
    return int(row["count"]) if row is not None else 0


def count_chunks() -> int:
    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM chunks").fetchone()
    return int(row["count"]) if row is not None else 0


def last_imported_at() -> str | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT MAX(imported_at) AS imported_at FROM documents"
        ).fetchone()
    if row is None:
        return None
    return row["imported_at"]


def list_chunks_for_retrieval() -> list[dict[str, object]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                chunks.chunk_id,
                chunks.document_id,
                documents.title,
                documents.category,
                documents.source_path,
                chunks.section_title,
                chunks.chunk_index,
                chunks.text,
                chunks.token_count
            FROM chunks
            INNER JOIN documents ON documents.document_id = chunks.document_id
            ORDER BY documents.title ASC, chunks.chunk_index ASC
            """
        ).fetchall()

    return [dict(row) for row in rows]

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.config import ensure_runtime_directories, get_settings


def _ensure_column(
    connection: sqlite3.Connection,
    table_name: str,
    column_name: str,
    column_definition: str,
) -> None:
    existing_columns = {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    if column_name in existing_columns:
        return
    connection.execute(
        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}"
    )


def initialize_database() -> None:
    ensure_runtime_directories()
    settings = get_settings()
    with sqlite3.connect(settings.db_path) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                document_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                version TEXT NOT NULL,
                effective_date TEXT,
                source_path TEXT NOT NULL,
                source_format TEXT NOT NULL,
                chunk_count INTEGER NOT NULL,
                imported_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                section_title TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                text TEXT NOT NULL,
                token_count INTEGER NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(document_id)
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id)"
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_message_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                message_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                run_id TEXT,
                citations_json TEXT,
                support_card_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(session_id) REFERENCES sessions(session_id)
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_session_id ON messages(session_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at)"
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                session_id TEXT,
                user_message_id TEXT,
                assistant_message_id TEXT,
                turn_index INTEGER,
                question TEXT NOT NULL,
                answer_text TEXT NOT NULL,
                answer_status TEXT NOT NULL,
                confidence TEXT NOT NULL,
                answer_mode TEXT NOT NULL DEFAULT 'deterministic',
                requested_answer_mode TEXT NOT NULL DEFAULT 'auto',
                llm_provider TEXT NOT NULL DEFAULT 'none',
                llm_model TEXT,
                decision_sources_json TEXT NOT NULL DEFAULT '{"answer":"deterministic","extraction":"deterministic","routing":"deterministic","proposal":"deterministic"}',
                degraded_from_llm INTEGER NOT NULL DEFAULT 0,
                fallback_reason TEXT,
                support_card_json TEXT,
                answer_rationale TEXT NOT NULL,
                citations_json TEXT NOT NULL,
                retrieved_chunks_json TEXT NOT NULL,
                action_proposal_json TEXT,
                proposal_revision_history_json TEXT NOT NULL DEFAULT '[]',
                approved_payload_snapshot_json TEXT,
                proposal_status TEXT NOT NULL,
                execution_status TEXT NOT NULL,
                execution_result_json TEXT,
                latency_ms INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                answered_at TEXT NOT NULL,
                proposal_created_at TEXT,
                proposal_updated_at TEXT,
                approved_at TEXT,
                rejected_at TEXT,
                executed_at TEXT
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC)"
        )
        _ensure_column(
            connection,
            "runs",
            "session_id",
            "TEXT",
        )
        _ensure_column(
            connection,
            "runs",
            "user_message_id",
            "TEXT",
        )
        _ensure_column(
            connection,
            "runs",
            "assistant_message_id",
            "TEXT",
        )
        _ensure_column(
            connection,
            "runs",
            "turn_index",
            "INTEGER",
        )
        _ensure_column(
            connection,
            "runs",
            "answer_mode",
            "TEXT NOT NULL DEFAULT 'deterministic'",
        )
        _ensure_column(
            connection,
            "runs",
            "requested_answer_mode",
            "TEXT NOT NULL DEFAULT 'auto'",
        )
        _ensure_column(
            connection,
            "runs",
            "llm_provider",
            "TEXT NOT NULL DEFAULT 'none'",
        )
        _ensure_column(connection, "runs", "llm_model", "TEXT")
        _ensure_column(
            connection,
            "runs",
            "decision_sources_json",
            "TEXT NOT NULL DEFAULT '{\"answer\":\"deterministic\",\"extraction\":\"deterministic\",\"routing\":\"deterministic\",\"proposal\":\"deterministic\"}'",
        )
        _ensure_column(
            connection,
            "runs",
            "degraded_from_llm",
            "INTEGER NOT NULL DEFAULT 0",
        )
        _ensure_column(connection, "runs", "fallback_reason", "TEXT")
        _ensure_column(connection, "runs", "support_card_json", "TEXT")
        _ensure_column(
            connection,
            "runs",
            "proposal_revision_history_json",
            "TEXT NOT NULL DEFAULT '[]'",
        )
        _ensure_column(
            connection,
            "runs",
            "approved_payload_snapshot_json",
            "TEXT",
        )
        _ensure_column(
            connection,
            "runs",
            "execution_result_json",
            "TEXT",
        )
        _ensure_column(
            connection,
            "runs",
            "proposal_created_at",
            "TEXT",
        )
        _ensure_column(
            connection,
            "runs",
            "proposal_updated_at",
            "TEXT",
        )
        _ensure_column(connection, "runs", "approved_at", "TEXT")
        _ensure_column(connection, "runs", "rejected_at", "TEXT")
        _ensure_column(connection, "runs", "executed_at", "TEXT")
        _backfill_sessions_and_messages(connection)
        connection.commit()


def _excerpt(value: str, limit: int = 42) -> str:
    collapsed = " ".join(value.split())
    if len(collapsed) <= limit:
        return collapsed
    return f"{collapsed[: limit - 3].rstrip()}..."


def _backfill_sessions_and_messages(connection: sqlite3.Connection) -> None:
    rows = connection.execute(
        """
        SELECT
            run_id,
            session_id,
            user_message_id,
            assistant_message_id,
            turn_index,
            question,
            answer_text,
            citations_json,
            support_card_json,
            created_at,
            answered_at
        FROM runs
        WHERE
            session_id IS NULL
            OR user_message_id IS NULL
            OR assistant_message_id IS NULL
            OR turn_index IS NULL
        ORDER BY created_at ASC
        """
    ).fetchall()

    for row in rows:
        session_id = row["session_id"] or f"session_{row['run_id']}"
        user_message_id = row["user_message_id"] or f"msg_{row['run_id']}_user"
        assistant_message_id = row["assistant_message_id"] or f"msg_{row['run_id']}_assistant"
        created_at = row["created_at"]
        answered_at = row["answered_at"] or created_at

        connection.execute(
            """
            INSERT OR IGNORE INTO sessions (
                session_id,
                title,
                status,
                created_at,
                updated_at,
                last_message_at
            ) VALUES (?, ?, 'active', ?, ?, ?)
            """,
            (
                session_id,
                _excerpt(row["question"]),
                created_at,
                answered_at,
                answered_at,
            ),
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO messages (
                message_id,
                session_id,
                role,
                content,
                run_id,
                citations_json,
                support_card_json,
                created_at
            ) VALUES (?, ?, 'user', ?, NULL, NULL, NULL, ?)
            """,
            (
                user_message_id,
                session_id,
                row["question"],
                created_at,
            ),
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO messages (
                message_id,
                session_id,
                role,
                content,
                run_id,
                citations_json,
                support_card_json,
                created_at
            ) VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?)
            """,
            (
                assistant_message_id,
                session_id,
                row["answer_text"],
                row["run_id"],
                row["citations_json"],
                row["support_card_json"],
                answered_at,
            ),
        )

        connection.execute(
            """
            UPDATE runs
            SET
                session_id = ?,
                user_message_id = ?,
                assistant_message_id = ?,
                turn_index = COALESCE(turn_index, 1)
            WHERE run_id = ?
            """,
            (
                session_id,
                user_message_id,
                assistant_message_id,
                row["run_id"],
            ),
        )

        connection.execute(
            """
            UPDATE sessions
            SET
                updated_at = ?,
                last_message_at = ?
            WHERE session_id = ?
            """,
            (
                answered_at,
                answered_at,
                session_id,
            ),
        )


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    initialize_database()
    settings = get_settings()
    connection = sqlite3.connect(settings.db_path)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def database_path() -> Path:
    return get_settings().db_path

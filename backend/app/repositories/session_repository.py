from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.database import get_connection
from app.repositories.run_repository import deserialize_run_row, get_run
from app.schemas.questions import Citation, SupportCard
from app.schemas.sessions import (
    SessionDetailResponse,
    SessionMessage,
    SessionMessageRunSummary,
    SessionSummary,
)


def _excerpt(value: str, limit: int = 72) -> str:
    collapsed = " ".join(value.split())
    if len(collapsed) <= limit:
        return collapsed
    return f"{collapsed[: limit - 3].rstrip()}..."


def create_session_record(
    *,
    session_id: str,
    title: str,
    created_at: str,
    updated_at: str,
    last_message_at: str,
    status: str = "active",
) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO sessions (
                session_id,
                title,
                status,
                created_at,
                updated_at,
                last_message_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                title,
                status,
                created_at,
                updated_at,
                last_message_at,
            ),
        )


def update_session_title(session_id: str, title: str, updated_at: str) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE sessions
            SET
                title = ?,
                updated_at = ?
            WHERE session_id = ?
            """,
            (title, updated_at, session_id),
        )


def touch_session(session_id: str, timestamp: str) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE sessions
            SET
                updated_at = ?,
                last_message_at = ?
            WHERE session_id = ?
            """,
            (timestamp, timestamp, session_id),
        )


def create_message_record(
    *,
    message_id: str,
    session_id: str,
    role: str,
    content: str,
    created_at: str,
    run_id: str | None = None,
    citations: list[dict[str, Any]] | None = None,
    support_card: dict[str, Any] | None = None,
) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO messages (
                message_id,
                session_id,
                role,
                content,
                run_id,
                citations_json,
                support_card_json,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                session_id,
                role,
                content,
                run_id,
                json.dumps(citations) if citations is not None else None,
                json.dumps(support_card) if support_card is not None else None,
                created_at,
            ),
        )


def count_session_turns(session_id: str) -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS total FROM runs WHERE session_id = ?",
            (session_id,),
        ).fetchone()
    return int(row["total"] if row else 0)


def count_session_user_turns(session_id: str) -> int:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM messages
            WHERE session_id = ?
              AND role = 'user'
            """,
            (session_id,),
        ).fetchone()
    return int(row["total"] if row else 0)


def list_recent_context_messages(
    session_id: str, *, limit: int = 6
) -> list[dict[str, str]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT role, content
            FROM messages
            WHERE session_id = ?
              AND (
                role = 'user'
                OR (role = 'assistant' AND run_id IS NOT NULL)
              )
            ORDER BY created_at DESC, rowid DESC
            LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()

    return [
        {"role": row["role"], "content": row["content"]}
        for row in reversed(rows)
        if row["role"] in {"user", "assistant"}
    ]


def _deserialize_session_run_summary(row: Any) -> SessionMessageRunSummary:
    action_proposal = (
        json.loads(row["action_proposal_json"])
        if row["action_proposal_json"] is not None
        else None
    )
    return SessionMessageRunSummary(
        run_id=row["run_id"],
        answer_status=row["answer_status"],
        confidence=row["confidence"],
        proposal_status=row["proposal_status"],
        execution_status=row["execution_status"],
        llm_provider=row["llm_provider"] or "none",
        decision_sources=(
            json.loads(row["decision_sources_json"])
            if row["decision_sources_json"] is not None
            else {
                "answer": "deterministic",
                "extraction": "deterministic",
                "routing": "deterministic",
                "proposal": "deterministic",
            }
        ),
        degraded_from_llm=bool(row["degraded_from_llm"]),
        fallback_reason=row["fallback_reason"],
        tool_name=action_proposal["tool_name"] if action_proposal else None,
        answered_at=row["answered_at"],
    )


def list_sessions(limit: int = 20) -> list[SessionSummary]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                s.session_id,
                s.title,
                s.status,
                s.created_at,
                s.updated_at,
                s.last_message_at,
                (
                    SELECT m.content
                    FROM messages m
                    WHERE m.session_id = s.session_id
                    ORDER BY m.created_at DESC, m.rowid DESC
                    LIMIT 1
                ) AS last_message_content,
                (
                    SELECT m.run_id
                    FROM messages m
                    WHERE m.session_id = s.session_id
                      AND m.role = 'assistant'
                      AND m.run_id IS NOT NULL
                    ORDER BY m.created_at DESC, m.rowid DESC
                    LIMIT 1
                ) AS last_run_id,
                (
                    SELECT COUNT(*)
                    FROM messages m
                    WHERE m.session_id = s.session_id
                      AND m.role = 'user'
                ) AS turn_count
            FROM sessions s
            ORDER BY s.last_message_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        run_rows = connection.execute(
            """
            SELECT
                run_id,
                answer_status,
                proposal_status
            FROM runs
            WHERE run_id IN (
                SELECT m.run_id
                FROM messages m
                WHERE m.run_id IS NOT NULL
            )
            """
        ).fetchall()

    run_lookup = {
        row["run_id"]: {
            "answer_status": row["answer_status"],
            "proposal_status": row["proposal_status"],
        }
        for row in run_rows
    }

    sessions: list[SessionSummary] = []
    for row in rows:
        last_run = run_lookup.get(row["last_run_id"])
        sessions.append(
            SessionSummary(
                session_id=row["session_id"],
                title=row["title"],
                status=row["status"],
                last_message_excerpt=_excerpt(row["last_message_content"] or row["title"]),
                last_message_at=row["last_message_at"],
                last_run_id=row["last_run_id"],
                last_status=(last_run["answer_status"] if last_run else None),
                last_proposal_status=(last_run["proposal_status"] if last_run else None),
                turn_count=int(row["turn_count"] or 0),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        )

    return sessions


def get_session_summary(session_id: str) -> SessionSummary | None:
    for session in list_sessions(limit=200):
        if session.session_id == session_id:
            return session
    return None


def get_session(session_id: str) -> SessionDetailResponse | None:
    with get_connection() as connection:
        session_row = connection.execute(
            """
            SELECT
                session_id,
                title,
                status,
                created_at,
                updated_at,
                last_message_at
            FROM sessions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()
        if session_row is None:
            return None

        message_rows = connection.execute(
            """
            SELECT
                message_id,
                session_id,
                role,
                content,
                run_id,
                citations_json,
                support_card_json,
                created_at
            FROM messages
            WHERE session_id = ?
            ORDER BY created_at ASC, rowid ASC
            """,
            (session_id,),
        ).fetchall()

        run_ids = [row["run_id"] for row in message_rows if row["run_id"] is not None]
        run_rows: list[Any] = []
        if run_ids:
            placeholders = ",".join("?" for _ in run_ids)
            run_rows = connection.execute(
                f"""
                SELECT
                    run_id,
                    session_id,
                    user_message_id,
                    assistant_message_id,
                    turn_index,
                    question,
                    answer_text,
                    answer_status,
                    confidence,
                    answer_mode,
                    requested_answer_mode,
                    llm_provider,
                    llm_model,
                    decision_sources_json,
                    degraded_from_llm,
                    fallback_reason,
                    support_card_json,
                    answer_rationale,
                    citations_json,
                    retrieved_chunks_json,
                    action_proposal_json,
                    proposal_revision_history_json,
                    approved_payload_snapshot_json,
                    proposal_status,
                    execution_status,
                    execution_result_json,
                    latency_ms,
                    created_at,
                    answered_at,
                    proposal_created_at,
                    proposal_updated_at,
                    approved_at,
                    rejected_at,
                    executed_at
                FROM runs
                WHERE run_id IN ({placeholders})
                """,
                run_ids,
            ).fetchall()

    run_summary_lookup = {
        row["run_id"]: _deserialize_session_run_summary(row) for row in run_rows
    }

    messages: list[SessionMessage] = []
    selected_message_id: str | None = None
    for row in message_rows:
        citations = (
            [Citation.model_validate(item) for item in json.loads(row["citations_json"])]
            if row["citations_json"]
            else []
        )
        support_card = (
            SupportCard.model_validate(json.loads(row["support_card_json"]))
            if row["support_card_json"]
            else None
        )
        run_summary = (
            run_summary_lookup.get(row["run_id"]) if row["run_id"] is not None else None
        )
        messages.append(
            SessionMessage(
                message_id=row["message_id"],
                session_id=row["session_id"],
                role=row["role"],
                content=row["content"],
                run_id=row["run_id"],
                run_summary=run_summary,
                citations=citations,
                support_card=support_card,
                created_at=row["created_at"],
            )
        )
        if row["role"] == "assistant":
            selected_message_id = row["message_id"]

    return SessionDetailResponse(
        session_id=session_row["session_id"],
        title=session_row["title"],
        status=session_row["status"],
        created_at=session_row["created_at"],
        updated_at=session_row["updated_at"],
        last_message_at=session_row["last_message_at"],
        selected_message_id=selected_message_id,
        messages=messages,
    )


def delete_session(session_id: str) -> bool:
    execution_artifacts: list[Path] = []

    with get_connection() as connection:
        session_row = connection.execute(
            "SELECT session_id FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if session_row is None:
            return False

        run_rows = connection.execute(
            """
            SELECT execution_result_json
            FROM runs
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchall()

        settings = get_settings()
        artifact_root = settings.execution_output_dir.resolve()
        for row in run_rows:
            execution_result = (
                json.loads(row["execution_result_json"])
                if row["execution_result_json"] is not None
                else None
            )
            output = execution_result.get("output") if isinstance(execution_result, dict) else None
            artifact_path = output.get("artifact_path") if isinstance(output, dict) else None
            if not artifact_path:
                continue

            candidate = Path(artifact_path).expanduser().resolve()
            try:
                candidate.relative_to(artifact_root)
            except ValueError:
                continue
            execution_artifacts.append(candidate)

        connection.execute("DELETE FROM runs WHERE session_id = ?", (session_id,))
        connection.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        connection.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))

    settings = get_settings()
    artifact_root = settings.execution_output_dir.resolve()
    for artifact_path in execution_artifacts:
        if artifact_path.is_file():
            artifact_path.unlink(missing_ok=True)
        parent = artifact_path.parent
        while parent != artifact_root and parent != parent.parent:
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent

    return True


def fetch_run_for_message(message_id: str) -> RunDetailResponse | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT run_id
            FROM messages
            WHERE message_id = ?
            """,
            (message_id,),
        ).fetchone()
    if row is None or row["run_id"] is None:
        return None
    return get_run(row["run_id"])

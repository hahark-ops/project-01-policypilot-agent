from __future__ import annotations

import json
from typing import Any

from app.core.database import get_connection
from app.schemas.questions import RunDetailResponse, RunSummary


def _loads_optional_json(value: str | None, fallback: Any) -> Any:
    if value is None:
        return fallback
    return json.loads(value)


def _deserialize_run_row(row: Any) -> dict[str, Any]:
    action_proposal = _loads_optional_json(row["action_proposal_json"], None)
    proposal_revision_history = _loads_optional_json(
        row["proposal_revision_history_json"], []
    )

    if (
        action_proposal is not None
        and not proposal_revision_history
        and row["proposal_created_at"] is not None
    ):
        proposal_revision_history = [
            {
                "proposal_revision": action_proposal["proposal_revision"],
                "draft_payload": action_proposal["draft_payload"],
                "draft_field_sources": action_proposal.get("draft_field_sources", {}),
                "draft_list_item_sources": action_proposal.get(
                    "draft_list_item_sources", {}
                ),
                "saved_at": row["proposal_created_at"],
                "status": action_proposal["status"],
            }
        ]

    return {
        "run_id": row["run_id"],
        "session_id": row["session_id"],
        "user_message_id": row["user_message_id"],
        "assistant_message_id": row["assistant_message_id"],
        "turn_index": int(row["turn_index"] or 1),
        "question": row["question"],
        "answer": row["answer_text"],
        "status": row["answer_status"],
        "confidence": row["confidence"],
        "answer_mode": row["answer_mode"] or "deterministic",
        "requested_answer_mode": row["requested_answer_mode"] or "auto",
        "llm_provider": row["llm_provider"] or "none",
        "llm_model": row["llm_model"],
        "decision_sources": _loads_optional_json(
            row["decision_sources_json"],
            {
                "answer": "deterministic",
                "extraction": "deterministic",
                "routing": "deterministic",
                "proposal": "deterministic",
            },
        ),
        "degraded_from_llm": bool(row["degraded_from_llm"]),
        "fallback_reason": row["fallback_reason"],
        "support_card": _loads_optional_json(row["support_card_json"], None),
        "answer_rationale": row["answer_rationale"],
        "citations": json.loads(row["citations_json"]),
        "retrieved_chunks": json.loads(row["retrieved_chunks_json"]),
        "action_proposal": action_proposal,
        "proposal_revision_history": proposal_revision_history,
        "approved_payload_snapshot": _loads_optional_json(
            row["approved_payload_snapshot_json"], None
        ),
        "proposal_status": row["proposal_status"],
        "execution_status": row["execution_status"],
        "execution_result": _loads_optional_json(row["execution_result_json"], None),
        "latency_ms": int(row["latency_ms"]),
        "created_at": row["created_at"],
        "answered_at": row["answered_at"],
        "proposal_created_at": row["proposal_created_at"],
        "proposal_updated_at": row["proposal_updated_at"],
        "approved_at": row["approved_at"],
        "rejected_at": row["rejected_at"],
        "executed_at": row["executed_at"],
    }


def deserialize_run_row(row: Any) -> dict[str, Any]:
    return _deserialize_run_row(row)


def create_run(record: dict[str, Any]) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO runs (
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
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["run_id"],
                record["session_id"],
                record["user_message_id"],
                record["assistant_message_id"],
                record["turn_index"],
                record["question"],
                record["answer_text"],
                record["answer_status"],
                record["confidence"],
                record["answer_mode"],
                record["requested_answer_mode"],
                record["llm_provider"],
                record["llm_model"],
                json.dumps(record["decision_sources"]),
                int(record["degraded_from_llm"]),
                record["fallback_reason"],
                (
                    json.dumps(record["support_card"])
                    if record["support_card"] is not None
                    else None
                ),
                record["answer_rationale"],
                json.dumps(record["citations"]),
                json.dumps(record["retrieved_chunks"]),
                (
                    json.dumps(record["action_proposal"])
                    if record["action_proposal"] is not None
                    else None
                ),
                json.dumps(record["proposal_revision_history"]),
                (
                    json.dumps(record["approved_payload_snapshot"])
                    if record["approved_payload_snapshot"] is not None
                    else None
                ),
                record["proposal_status"],
                record["execution_status"],
                (
                    json.dumps(record["execution_result"])
                    if record["execution_result"] is not None
                    else None
                ),
                record["latency_ms"],
                record["created_at"],
                record["answered_at"],
                record["proposal_created_at"],
                record["proposal_updated_at"],
                record["approved_at"],
                record["rejected_at"],
                record["executed_at"],
            ),
        )


def get_run_record(run_id: str) -> dict[str, Any] | None:
    with get_connection() as connection:
        row = connection.execute(
            """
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
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()

    if row is None:
        return None
    return _deserialize_run_row(row)


def update_run_record(record: dict[str, Any]) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE runs
            SET
                session_id = ?,
                user_message_id = ?,
                assistant_message_id = ?,
                turn_index = ?,
                question = ?,
                answer_text = ?,
                answer_status = ?,
                confidence = ?,
                answer_mode = ?,
                requested_answer_mode = ?,
                llm_provider = ?,
                llm_model = ?,
                decision_sources_json = ?,
                degraded_from_llm = ?,
                fallback_reason = ?,
                support_card_json = ?,
                answer_rationale = ?,
                citations_json = ?,
                retrieved_chunks_json = ?,
                action_proposal_json = ?,
                proposal_revision_history_json = ?,
                approved_payload_snapshot_json = ?,
                proposal_status = ?,
                execution_status = ?,
                execution_result_json = ?,
                latency_ms = ?,
                created_at = ?,
                answered_at = ?,
                proposal_created_at = ?,
                proposal_updated_at = ?,
                approved_at = ?,
                rejected_at = ?,
                executed_at = ?
            WHERE run_id = ?
            """,
            (
                record["session_id"],
                record["user_message_id"],
                record["assistant_message_id"],
                record["turn_index"],
                record["question"],
                record["answer"],
                record["status"],
                record["confidence"],
                record["answer_mode"],
                record["requested_answer_mode"],
                record["llm_provider"],
                record["llm_model"],
                json.dumps(record["decision_sources"]),
                int(record["degraded_from_llm"]),
                record["fallback_reason"],
                (
                    json.dumps(record["support_card"])
                    if record["support_card"] is not None
                    else None
                ),
                record["answer_rationale"],
                json.dumps(record["citations"]),
                json.dumps(record["retrieved_chunks"]),
                (
                    json.dumps(record["action_proposal"])
                    if record["action_proposal"] is not None
                    else None
                ),
                json.dumps(record["proposal_revision_history"]),
                (
                    json.dumps(record["approved_payload_snapshot"])
                    if record["approved_payload_snapshot"] is not None
                    else None
                ),
                record["proposal_status"],
                record["execution_status"],
                (
                    json.dumps(record["execution_result"])
                    if record["execution_result"] is not None
                    else None
                ),
                record["latency_ms"],
                record["created_at"],
                record["answered_at"],
                record["proposal_created_at"],
                record["proposal_updated_at"],
                record["approved_at"],
                record["rejected_at"],
                record["executed_at"],
                record["run_id"],
            ),
        )


def list_runs(limit: int = 20) -> list[RunSummary]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                run_id,
                session_id,
                question,
                answer_status,
                confidence,
                answer_mode,
                requested_answer_mode,
                llm_provider,
                llm_model,
                decision_sources_json,
                degraded_from_llm,
                fallback_reason,
                citations_json,
                proposal_status,
                execution_status,
                created_at
            FROM runs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    runs: list[RunSummary] = []
    for row in rows:
        citations = json.loads(row["citations_json"])
        question = row["question"]
        excerpt = question if len(question) <= 92 else f"{question[:89]}..."
        runs.append(
            RunSummary(
                run_id=row["run_id"],
                session_id=row["session_id"],
                question_excerpt=excerpt,
                answer_status=row["answer_status"],
                confidence=row["confidence"],
                answer_mode=row["answer_mode"] or "deterministic",
                requested_answer_mode=row["requested_answer_mode"] or "auto",
                llm_provider=row["llm_provider"] or "none",
                llm_model=row["llm_model"],
                decision_sources=_loads_optional_json(
                    row["decision_sources_json"],
                    {
                        "answer": "deterministic",
                        "extraction": "deterministic",
                        "routing": "deterministic",
                        "proposal": "deterministic",
                    },
                ),
                degraded_from_llm=bool(row["degraded_from_llm"]),
                fallback_reason=row["fallback_reason"],
                citation_count=len(citations),
                proposal_status=row["proposal_status"],
                execution_status=row["execution_status"],
                created_at=row["created_at"],
            )
        )

    return runs


def get_run(run_id: str) -> RunDetailResponse | None:
    record = get_run_record(run_id)
    if record is None:
        return None
    return RunDetailResponse.model_validate(record)


def delete_run(run_id: str) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                run_id,
                session_id,
                user_message_id,
                assistant_message_id
            FROM runs
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()
        if row is None:
            return False

        result = connection.execute(
            """
            DELETE FROM runs
            WHERE run_id = ?
            """,
            (run_id,),
        )

        if row["user_message_id"]:
            connection.execute(
                "DELETE FROM messages WHERE message_id = ?",
                (row["user_message_id"],),
            )
        if row["assistant_message_id"]:
            connection.execute(
                "DELETE FROM messages WHERE message_id = ?",
                (row["assistant_message_id"],),
            )

        session_id = row["session_id"]
        if session_id:
            latest_message = connection.execute(
                """
                SELECT created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
            if latest_message is None:
                connection.execute(
                    "DELETE FROM sessions WHERE session_id = ?",
                    (session_id,),
                )
            else:
                connection.execute(
                    """
                    UPDATE sessions
                    SET
                        updated_at = ?,
                        last_message_at = ?
                    WHERE session_id = ?
                    """,
                    (
                        latest_message["created_at"],
                        latest_message["created_at"],
                        session_id,
                    ),
                )

    return result.rowcount > 0

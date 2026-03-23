from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.answer_modes import DecisionMode
from app.repositories.run_repository import create_run, get_run
from app.repositories.session_repository import (
    count_session_user_turns,
    create_message_record,
    create_session_record,
    delete_session,
    get_session,
    get_session_summary,
    list_recent_context_messages,
    list_sessions,
    touch_session,
    update_session_title,
)
from app.schemas.questions import QuestionAskResponse, RunDetailResponse
from app.schemas.sessions import (
    CreateSessionResponse,
    PostSessionMessageResponse,
    SessionDetailResponse,
    SessionsListResponse,
)
from app.services.questions import generate_answer, get_system_status


def _iso_timestamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _session_title(question: str) -> str:
    collapsed = " ".join(question.split())
    if len(collapsed) <= 42:
        return collapsed
    return f"{collapsed[:39].rstrip()}..."


def _ensure_ready() -> None:
    system_status = get_system_status()
    if system_status.status != "ready":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Policy corpus is not ready yet. Import the seed corpus and wait for readiness "
                "before asking questions."
            ),
        )


def _create_session_record_and_read() -> SessionDetailResponse:
    created_at = _iso_timestamp()
    session_id = f"session_{uuid4().hex[:12]}"
    create_session_record(
        session_id=session_id,
        title="새 대화",
        created_at=created_at,
        updated_at=created_at,
        last_message_at=created_at,
    )
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=500, detail="Failed to create session.")
    return session


def _build_error_bubble_message() -> str:
    return (
        "답변 생성 중 문제가 발생했습니다. 질문은 저장되었으며, 잠시 후 다시 시도할 수 있습니다."
    )


def _build_turn_response(
    *,
    session_id: str,
    user_message_id: str,
    assistant_message_id: str,
    run_id: str | None,
) -> PostSessionMessageResponse:
    session_summary = get_session_summary(session_id)
    updated_session = get_session(session_id)
    if session_summary is None or updated_session is None:
        raise HTTPException(status_code=500, detail="Failed to persist session turn.")

    user_message = next(
        message for message in updated_session.messages if message.message_id == user_message_id
    )
    assistant_message = next(
        message
        for message in updated_session.messages
        if message.message_id == assistant_message_id
    )
    run = get_run(run_id) if run_id is not None else None
    if run_id is not None and run is None:
        raise HTTPException(status_code=500, detail="Failed to persist run snapshot.")

    return PostSessionMessageResponse(
        session_id=session_id,
        session_summary=session_summary,
        user_message=user_message,
        assistant_message=assistant_message,
        run=run,
    )


def create_session() -> CreateSessionResponse:
    session = _create_session_record_and_read()
    return CreateSessionResponse(session=session)


def read_sessions() -> SessionsListResponse:
    sessions = list_sessions()
    return SessionsListResponse(total=len(sessions), sessions=sessions)


def read_session(session_id: str) -> SessionDetailResponse:
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


def remove_session(session_id: str) -> None:
    deleted = delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")


def post_session_message(
    *,
    session_id: str,
    question: str,
    requested_decision_mode: DecisionMode | None = None,
    ensure_ready: bool = True,
) -> PostSessionMessageResponse:
    if ensure_ready:
        _ensure_ready()
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")

    previous_messages = list_recent_context_messages(session_id, limit=6)
    created_at = _iso_timestamp()
    user_message_id = f"msg_{uuid4().hex[:12]}"
    assistant_message_id = f"msg_{uuid4().hex[:12]}"
    turn_index = count_session_user_turns(session_id) + 1

    create_message_record(
        message_id=user_message_id,
        session_id=session_id,
        role="user",
        content=question,
        created_at=created_at,
    )

    try:
        generated = generate_answer(
            question,
            requested_decision_mode=requested_decision_mode,
            conversation_messages=previous_messages,
        )
    except Exception:
        answered_at = _iso_timestamp()
        create_message_record(
            message_id=assistant_message_id,
            session_id=session_id,
            role="assistant",
            content=_build_error_bubble_message(),
            created_at=answered_at,
        )
        if session.title == "새 대화" and turn_index == 1:
            update_session_title(session_id, _session_title(question), answered_at)
        touch_session(session_id, answered_at)
        return _build_turn_response(
            session_id=session_id,
            user_message_id=user_message_id,
            assistant_message_id=assistant_message_id,
            run_id=None,
        )

    answered_at = _iso_timestamp()
    run_id = f"run_{uuid4().hex[:12]}"

    proposal_history = []
    if generated.action_proposal is not None:
        proposal_history.append(
            {
                "proposal_revision": generated.action_proposal.proposal_revision,
                "draft_payload": generated.action_proposal.draft_payload,
                "draft_field_sources": generated.action_proposal.draft_field_sources,
                "draft_list_item_sources": generated.action_proposal.draft_list_item_sources,
                "saved_at": answered_at,
                "status": generated.action_proposal.status,
            }
        )

    create_run(
        {
            "run_id": run_id,
            "session_id": session_id,
            "user_message_id": user_message_id,
            "assistant_message_id": assistant_message_id,
            "turn_index": turn_index,
            "question": question,
            "answer_text": generated.answer_text,
            "answer_status": generated.answer_status,
            "confidence": generated.confidence,
            "answer_mode": generated.answer_mode,
            "requested_answer_mode": generated.requested_answer_mode,
            "llm_provider": generated.llm_provider,
            "llm_model": generated.llm_model,
            "decision_sources": generated.decision_sources.model_dump(),
            "degraded_from_llm": generated.degraded_from_llm,
            "fallback_reason": generated.fallback_reason,
            "support_card": (
                generated.support_card.model_dump()
                if generated.support_card is not None
                else None
            ),
            "answer_rationale": generated.rationale,
            "citations": [citation.model_dump() for citation in generated.citations],
            "retrieved_chunks": [
                retrieved_chunk.model_dump()
                for retrieved_chunk in generated.retrieved_chunks
            ],
            "action_proposal": (
                generated.action_proposal.model_dump()
                if generated.action_proposal is not None
                else None
            ),
            "proposal_revision_history": proposal_history,
            "approved_payload_snapshot": None,
            "proposal_status": (
                generated.action_proposal.status
                if generated.action_proposal
                else "no_action"
            ),
            "execution_status": "not_started",
            "execution_result": None,
            "latency_ms": generated.latency_ms,
            "created_at": created_at,
            "answered_at": answered_at,
            "proposal_created_at": answered_at if generated.action_proposal else None,
            "proposal_updated_at": answered_at if generated.action_proposal else None,
            "approved_at": None,
            "rejected_at": None,
            "executed_at": None,
        }
    )

    create_message_record(
        message_id=assistant_message_id,
        session_id=session_id,
        role="assistant",
        content=generated.answer_text,
        run_id=run_id,
        citations=[citation.model_dump() for citation in generated.citations],
        support_card=(
            generated.support_card.model_dump()
            if generated.support_card is not None
            else None
        ),
        created_at=answered_at,
    )

    if session.title == "새 대화" and turn_index == 1:
        update_session_title(session_id, _session_title(question), answered_at)
    touch_session(session_id, answered_at)

    return _build_turn_response(
        session_id=session_id,
        user_message_id=user_message_id,
        assistant_message_id=assistant_message_id,
        run_id=run_id,
    )


def create_session_with_first_turn(
    *,
    question: str,
    requested_decision_mode: DecisionMode | None = None,
) -> PostSessionMessageResponse:
    _ensure_ready()
    session = _create_session_record_and_read()
    return post_session_message(
        session_id=session.session_id,
        question=question,
        requested_decision_mode=requested_decision_mode,
        ensure_ready=False,
    )


def ask_question_compat(
    *,
    question: str,
    requested_decision_mode: DecisionMode | None = None,
) -> QuestionAskResponse:
    turn = create_session_with_first_turn(
        question=question,
        requested_decision_mode=requested_decision_mode,
    )
    run: RunDetailResponse | None = turn.run
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "The question was saved in a new session, but answer generation failed. "
                "Re-open the session and retry the request."
            ),
        )

    return QuestionAskResponse(
        run_id=run.run_id,
        answer=run.answer,
        status=run.status,
        confidence=run.confidence,
        answer_mode=run.answer_mode,
        requested_answer_mode=run.requested_answer_mode,
        llm_provider=run.llm_provider,
        llm_model=run.llm_model,
        decision_sources=run.decision_sources,
        degraded_from_llm=run.degraded_from_llm,
        fallback_reason=run.fallback_reason,
        support_card=run.support_card,
        citations=run.citations,
        action_proposal=run.action_proposal,
        latency_ms=run.latency_ms,
        created_at=run.created_at,
        answered_at=run.answered_at,
    )

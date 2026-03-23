from fastapi import APIRouter, Response, status

from app.schemas.sessions import (
    CreateSessionResponse,
    PostSessionMessageRequest,
    PostSessionMessageResponse,
    SessionDetailResponse,
    SessionsListResponse,
)
from app.services.session_chat import (
    create_session,
    post_session_message,
    read_session,
    read_sessions,
    remove_session,
)

router = APIRouter()


@router.post("/sessions", response_model=CreateSessionResponse, status_code=status.HTTP_201_CREATED)
def create_session_route() -> CreateSessionResponse:
    return create_session()


@router.get("/sessions", response_model=SessionsListResponse)
def read_sessions_route() -> SessionsListResponse:
    return read_sessions()


@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
def read_session_route(session_id: str) -> SessionDetailResponse:
    return read_session(session_id)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session_route(session_id: str) -> Response:
    remove_session(session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/sessions/{session_id}/messages",
    response_model=PostSessionMessageResponse,
)
def post_session_message_route(
    session_id: str,
    payload: PostSessionMessageRequest,
) -> PostSessionMessageResponse:
    return post_session_message(session_id=session_id, question=payload.question)

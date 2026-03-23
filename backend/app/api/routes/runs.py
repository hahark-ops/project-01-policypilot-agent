from fastapi import APIRouter, HTTPException, Response, status

from app.repositories.run_repository import delete_run, get_run, list_runs
from app.schemas.questions import (
    ActionApprovalRequest,
    ActionDraftUpdateRequest,
    RunDetailResponse,
    RunsListResponse,
)
from app.services.proposals import (
    approve_action_proposal,
    reject_action_proposal,
    update_action_draft,
)

router = APIRouter()


@router.get("/runs", response_model=RunsListResponse)
def read_runs() -> RunsListResponse:
    runs = list_runs()
    return RunsListResponse(total=len(runs), runs=runs)


@router.get("/runs/{run_id}", response_model=RunDetailResponse)
def read_run(run_id: str) -> RunDetailResponse:
    run = get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return run


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_run(run_id: str) -> Response:
    run = get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    if run.session_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Run deletion is not supported for session-backed conversations. "
                "Delete the session instead."
            ),
        )
    deleted = delete_run(run_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Run not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/runs/{run_id}/action-draft", response_model=RunDetailResponse)
def save_action_draft(
    run_id: str,
    payload: ActionDraftUpdateRequest,
) -> RunDetailResponse:
    return update_action_draft(run_id, payload.draft_payload)


@router.post("/runs/{run_id}/approve", response_model=RunDetailResponse)
def approve_action(
    run_id: str,
    payload: ActionApprovalRequest,
) -> RunDetailResponse:
    return approve_action_proposal(run_id, payload.proposal_revision)


@router.post("/runs/{run_id}/reject", response_model=RunDetailResponse)
def reject_action(run_id: str) -> RunDetailResponse:
    return reject_action_proposal(run_id)

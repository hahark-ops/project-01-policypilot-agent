from fastapi import APIRouter

from app.schemas.evaluations import (
    EvaluationRunRequest,
    EvaluationRunResponse,
    EvaluationRunsResponse,
)
from app.services.evaluations import (
    get_evaluation_run,
    list_evaluation_runs,
    run_evaluation_suite,
)

router = APIRouter()


@router.post("/evaluations/run", response_model=EvaluationRunResponse)
def run_evaluations(
    payload: EvaluationRunRequest | None = None,
) -> EvaluationRunResponse:
    return run_evaluation_suite(
        requested_decision_mode=payload.requested_decision_mode if payload else None
    )


@router.get("/evaluations", response_model=EvaluationRunsResponse)
def fetch_evaluations() -> EvaluationRunsResponse:
    return list_evaluation_runs()


@router.get("/evaluations/{evaluation_id}", response_model=EvaluationRunResponse)
def fetch_evaluation_run(evaluation_id: str) -> EvaluationRunResponse:
    return get_evaluation_run(evaluation_id)

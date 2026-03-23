from fastapi import APIRouter

from app.schemas.questions import QuestionAskRequest, QuestionAskResponse
from app.services.questions import ask_question

router = APIRouter()


@router.post("/questions/ask", response_model=QuestionAskResponse)
def create_answer(payload: QuestionAskRequest) -> QuestionAskResponse:
    return ask_question(payload.question)

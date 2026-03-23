from fastapi import APIRouter

from app.api.routes.documents import router as documents_router
from app.api.routes.evaluations import router as evaluations_router
from app.api.routes.questions import router as questions_router
from app.api.routes.runs import router as runs_router
from app.api.routes.seeds import router as seeds_router
from app.api.routes.sessions import router as sessions_router
from app.api.routes.system import router as system_router

api_router = APIRouter()
api_router.include_router(system_router, tags=["system"])
api_router.include_router(seeds_router, tags=["seed"])
api_router.include_router(documents_router, tags=["documents"])
api_router.include_router(questions_router, tags=["questions"])
api_router.include_router(sessions_router, tags=["sessions"])
api_router.include_router(runs_router, tags=["runs"])
api_router.include_router(evaluations_router, tags=["evaluations"])

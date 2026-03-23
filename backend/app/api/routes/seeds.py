from fastapi import APIRouter, HTTPException, status

from app.schemas.seed import SeedImportResponse
from app.services.seed_import import import_seed_corpus

router = APIRouter()


@router.post(
    "/seed/import",
    response_model=SeedImportResponse,
    status_code=status.HTTP_201_CREATED,
)
def import_seed_documents() -> SeedImportResponse:
    try:
        return import_seed_corpus()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

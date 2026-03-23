from fastapi import APIRouter

from app.repositories.document_repository import list_documents
from app.schemas.documents import DocumentsListResponse

router = APIRouter()


@router.get("/documents", response_model=DocumentsListResponse)
def read_documents() -> DocumentsListResponse:
    documents = list_documents()
    return DocumentsListResponse(total=len(documents), documents=documents)

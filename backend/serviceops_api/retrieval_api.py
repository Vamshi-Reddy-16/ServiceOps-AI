from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from serviceops_api.db.models import KnowledgeDocument, User, UserRole
from serviceops_api.db.session import get_db
from serviceops_api.retrieval import hybrid_search, ingest_document
from serviceops_api.security import require_csrf, require_roles

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    k: int = Field(default=5, ge=1, le=20)


@router.post("/documents", status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> dict:
    if actor is not None:
        require_csrf(request, db, actor)
    content = await file.read()
    try:
        document = ingest_document(
            db,
            filename=file.filename or "uploaded-document",
            content=content,
            source="dashboard_upload",
            uploaded_by=actor.id if actor else None,
        )
        db.commit()
        return _document(document)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/documents")
def list_documents(
    db: Session = Depends(get_db),
    _: User | None = Depends(
        require_roles(
            UserRole.ADMINISTRATOR,
            UserRole.OPERATIONS_MANAGER,
            UserRole.TECHNICIAN,
            UserRole.ESCALATION_AGENT,
            UserRole.READ_ONLY_ANALYST,
        )
    ),
) -> list[dict]:
    return [
        _document(row)
        for row in db.scalars(
            select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())
        )
    ]


@router.post("/search")
def search(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    _: User | None = Depends(
        require_roles(
            UserRole.ADMINISTRATOR,
            UserRole.OPERATIONS_MANAGER,
            UserRole.TECHNICIAN,
            UserRole.ESCALATION_AGENT,
            UserRole.READ_ONLY_ANALYST,
        )
    ),
) -> dict:
    return hybrid_search(db, payload.query, k=payload.k)


@router.get("/benchmark")
def benchmark_report(
    _: User | None = Depends(
        require_roles(
            UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER, UserRole.READ_ONLY_ANALYST
        )
    ),
) -> dict:
    try:
        import json
        from pathlib import Path

        real_report = Path("docs/evidence/retrieval-benchmark-7c.json")
        if not real_report.exists():
            real_report = Path("docs/evidence/retrieval-benchmark-real.json")
        report = (
            real_report if real_report.exists() else Path("docs/evidence/retrieval-benchmark.json")
        )
        return json.loads(report.read_text())
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="No benchmark report has been generated")


def _document(document: KnowledgeDocument) -> dict:
    return {
        "id": document.id,
        "filename": document.filename,
        "media_type": document.media_type,
        "sha256": document.sha256,
        "version": document.version,
        "index_status": document.index_status,
        "source": document.source,
        "metadata": document.metadata_json,
        "created_at": document.created_at,
    }

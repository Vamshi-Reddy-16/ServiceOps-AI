"""Evaluation Studio API backed by versioned local evidence artifacts."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from serviceops_api.db.models import User, UserRole
from serviceops_api.db.session import get_db
from serviceops_api.evaluation import report_csv, run_deterministic_evaluation
from serviceops_api.jobs import enqueue_job
from serviceops_api.security import current_user, require_csrf, require_roles

router = APIRouter(prefix="/api/v1/evaluations", tags=["evaluations"])
REPORT = Path("docs/evidence/milestone11-evaluation.json")
RELIABILITY = Path("docs/evidence/milestone11-reliability.json")


class EvaluationRunRequest(BaseModel):
    suite: str = Field(default="deterministic", min_length=3, max_length=80)
    idempotency_key: str = Field(min_length=8, max_length=160)


def _read(path: Path) -> dict:
    if not path.exists():
        raise HTTPException(status_code=404, detail="evaluation artifact is unavailable")
    return json.loads(path.read_text())


@router.get("/latest")
def latest(_: User | None = Depends(current_user)) -> dict:
    return _read(REPORT)


@router.get("/reliability")
def reliability(_: User | None = Depends(current_user)) -> dict:
    return _read(RELIABILITY)


@router.get("/history")
def history(_: User | None = Depends(current_user)) -> list[dict]:
    return [_read(REPORT)] if REPORT.exists() else []


@router.get("/download")
def download(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    _: User | None = Depends(current_user),
) -> Response:
    report = _read(REPORT)
    if format == "csv":
        return Response(
            report_csv(report),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=serviceops-evaluation.csv"},
        )
    return Response(
        json.dumps(report, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=serviceops-evaluation.json"},
    )


@router.post("/run", status_code=202)
def run_evaluation(
    payload: EvaluationRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> dict:
    require_csrf(request, db, actor)
    job = enqueue_job(
        job_type="ai_evaluation",
        payload={"mode": "deterministic", "suite": payload.suite},
        idempotency_key=payload.idempotency_key,
        created_by=actor.id if actor else None,
        correlation_id=request.state.request_id,
    )
    return {"job_id": job.id, "status": job.status, "mode": "deterministic"}


@router.post("/run-local", response_model=dict)
def run_local(
    _: User | None = Depends(require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)),
) -> dict:
    """Synchronous convenience endpoint for the local deterministic suite."""
    report = run_deterministic_evaluation()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return report

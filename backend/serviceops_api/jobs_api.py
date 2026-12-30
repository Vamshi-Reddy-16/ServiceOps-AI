import json
from time import sleep

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from serviceops_api.db.models import BackgroundJob, User, UserRole, WorkflowCheckpoint
from serviceops_api.db.session import SessionLocal, get_db
from serviceops_api.jobs import _redis, cancel_job, enqueue_job, retry_job
from serviceops_api.security import current_user, require_csrf, require_roles

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


class JobCreate(BaseModel):
    job_type: str
    payload: dict = Field(default_factory=dict)
    idempotency_key: str = Field(min_length=8, max_length=160)
    priority: int = Field(default=50, ge=0, le=100)
    deadline_seconds: int = Field(default=900, ge=10, le=86_400)


def _job(job: BackgroundJob) -> dict:
    return {
        "id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "priority": job.priority,
        "progress": job.progress,
        "payload": job.payload,
        "result": job.result,
        "error": job.error,
        "idempotency_key": job.idempotency_key,
        "correlation_id": job.correlation_id,
        "attempts": job.attempts,
        "worker_id": job.worker_id,
        "deadline_at": job.deadline_at,
        "created_at": job.created_at,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
    }


@router.post("", status_code=201)
def create_job(
    payload: JobCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> dict:
    require_csrf(request, db, actor)
    try:
        job = enqueue_job(
            **payload.model_dump(),
            created_by=actor.id if actor else None,
            correlation_id=request.state.request_id,
        )
        return _job(job)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("")
def list_jobs(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> list[dict]:
    query = select(BackgroundJob).order_by(BackgroundJob.created_at.desc()).limit(limit)
    if status:
        query = query.where(BackgroundJob.status == status)
    return [_job(item) for item in db.scalars(query)]


@router.get("/metrics")
def job_metrics(db: Session = Depends(get_db), _: User | None = Depends(current_user)) -> dict:
    rows = db.execute(
        select(BackgroundJob.status, func.count()).group_by(BackgroundJob.status)
    ).all()
    return {
        "counts": {status: count for status, count in rows},
        "redis_available": _redis() is not None,
        "worker_transport": "redis_wakeup_plus_postgres_ledger",
        "delivery_semantics": "at_least_once_transport_idempotent_business_effects",
    }


@router.get("/{job_id}")
def get_job(
    job_id: str, db: Session = Depends(get_db), _: User | None = Depends(current_user)
) -> dict:
    job = db.get(BackgroundJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return _job(job)


@router.post("/{job_id}/cancel")
def cancel(
    job_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> dict:
    require_csrf(request, db, actor)
    job = cancel_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return _job(job)


@router.post("/{job_id}/retry")
def retry(
    job_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> dict:
    require_csrf(request, db, actor)
    try:
        job = retry_job(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return _job(job)


@router.get("/{job_id}/events")
def job_events(
    job_id: str, db: Session = Depends(get_db), _: User | None = Depends(current_user)
) -> StreamingResponse:
    if db.get(BackgroundJob, job_id) is None:
        raise HTTPException(status_code=404, detail="job not found")

    def stream():
        for _ in range(60):
            with SessionLocal() as session:
                job = session.get(BackgroundJob, job_id)
                if not job:
                    return
                yield f"event: job\ndata: {json.dumps(_job(job), default=str)}\n\n"
                if job.status in {"succeeded", "failed", "cancelled", "dead_letter"}:
                    return
            sleep(1)

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.get("/checkpoints/{run_id}")
def checkpoints(
    run_id: str, db: Session = Depends(get_db), _: User | None = Depends(current_user)
) -> list[dict]:
    rows = db.scalars(
        select(WorkflowCheckpoint)
        .where(WorkflowCheckpoint.run_id == run_id)
        .order_by(WorkflowCheckpoint.version)
    )
    return [
        {
            "run_id": row.run_id,
            "version": row.version,
            "node": row.node,
            "state": row.state,
            "created_at": row.created_at,
        }
        for row in rows
    ]

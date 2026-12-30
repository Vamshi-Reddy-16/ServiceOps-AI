"""Durable jobs: PostgreSQL is the source of truth, Redis is a wake-up queue."""

from __future__ import annotations

import json
import os
import socket
from datetime import UTC, datetime, timedelta
from time import sleep
from typing import Any
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from serviceops_api.config import settings
from serviceops_api.db.models import BackgroundJob, JobStatus, OutboxEvent, WorkflowCheckpoint
from serviceops_api.db.session import SessionLocal
from serviceops_api.telemetry import increment

JOB_TYPES = {
    "optimization",
    "document_index",
    "transcription",
    "ai_evaluation",
    "full_day_simulation",
}


def _redis():
    if not settings.redis_url:
        return None
    try:
        from redis import Redis

        client = Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=1)
        client.ping()
        return client
    except Exception:
        return None


def enqueue_job(
    *,
    job_type: str,
    payload: dict[str, Any],
    idempotency_key: str,
    priority: int = 50,
    deadline_seconds: int = 900,
    created_by: str | None = None,
    correlation_id: str | None = None,
) -> BackgroundJob:
    if job_type not in JOB_TYPES:
        raise ValueError(f"unsupported job type: {job_type}")
    now = datetime.now(UTC)
    with SessionLocal.begin() as db:
        existing = db.scalar(
            select(BackgroundJob).where(BackgroundJob.idempotency_key == idempotency_key)
        )
        if existing:
            return existing
        job = BackgroundJob(
            id=f"job-{uuid4().hex[:16]}",
            job_type=job_type,
            status=JobStatus.QUEUED.value,
            priority=max(0, min(100, priority)),
            payload=payload,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id or f"corr-{uuid4().hex[:16]}",
            deadline_at=now + timedelta(seconds=deadline_seconds),
            created_by=created_by,
        )
        db.add(job)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            existing = db.scalar(
                select(BackgroundJob).where(BackgroundJob.idempotency_key == idempotency_key)
            )
            if existing:
                return existing
            raise
    client = _redis()
    if client:
        client.rpush(f"serviceops:jobs:{priority}", job.id)
    increment("serviceops_jobs_enqueued_total", job_type=job_type)
    return job


def cancel_job(job_id: str) -> BackgroundJob | None:
    with SessionLocal.begin() as db:
        job = db.get(BackgroundJob, job_id)
        if job is None:
            return None
        if job.status in {JobStatus.QUEUED.value, JobStatus.RUNNING.value}:
            job.status = JobStatus.CANCELLED.value
            job.finished_at = datetime.now(UTC)
        return job


def retry_job(job_id: str) -> BackgroundJob | None:
    with SessionLocal.begin() as db:
        job = db.get(BackgroundJob, job_id)
        if job is None:
            return None
        if job.status not in {JobStatus.FAILED.value, JobStatus.DEAD_LETTER.value}:
            raise ValueError("only failed or dead-letter jobs may be retried")
        job.status = JobStatus.QUEUED.value
        job.error = None
        job.finished_at = None
        job.lease_until = None
        job.deadline_at = datetime.now(UTC) + timedelta(seconds=900)
    client = _redis()
    if client:
        client.rpush(f"serviceops:jobs:{job.priority}", job.id)
    return job


def checkpoint_workflow(
    run_id: str, version: int, node: str, state: dict[str, Any], correlation_id: str | None = None
) -> None:
    sanitized = json.loads(json.dumps(state, default=str))
    with SessionLocal.begin() as db:
        db.merge(
            WorkflowCheckpoint(
                id=f"checkpoint-{run_id}-{version}",
                run_id=run_id,
                version=version,
                node=node,
                state=sanitized,
                correlation_id=correlation_id,
            )
        )


def add_outbox_event(
    *, event_key: str, event_type: str, aggregate_id: str, payload: dict[str, Any]
) -> None:
    with SessionLocal.begin() as db:
        if db.scalar(select(OutboxEvent).where(OutboxEvent.event_key == event_key)):
            return
        db.add(
            OutboxEvent(
                id=f"outbox-{uuid4().hex[:16]}",
                event_key=event_key,
                event_type=event_type,
                aggregate_id=aggregate_id,
                payload=payload,
                status="pending",
                attempts=0,
            )
        )


def claim_job(worker_id: str, lease_seconds: int = 120) -> BackgroundJob | None:
    now = datetime.now(UTC)
    with SessionLocal.begin() as db:
        job = db.execute(
            select(BackgroundJob)
            .where(
                or_(
                    BackgroundJob.status == JobStatus.QUEUED.value,
                    (BackgroundJob.status == JobStatus.RUNNING.value)
                    & (BackgroundJob.lease_until < now),
                ),
                (BackgroundJob.deadline_at.is_(None) | (BackgroundJob.deadline_at > now)),
            )
            .order_by(BackgroundJob.priority.desc(), BackgroundJob.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        ).scalar_one_or_none()
        if not job:
            return None
        job.status = JobStatus.RUNNING.value
        job.worker_id = worker_id
        job.attempts += 1
        job.started_at = job.started_at or now
        job.lease_until = now + timedelta(seconds=lease_seconds)
        increment("serviceops_jobs_started_total", job_type=job.job_type)
        return job


def update_progress(job_id: str, progress: int, result: dict[str, Any] | None = None) -> None:
    with SessionLocal.begin() as db:
        job = db.get(BackgroundJob, job_id)
        if job:
            job.progress = max(0, min(100, progress))
            if result is not None:
                job.result = result


def complete_job(job_id: str, result: dict[str, Any]) -> None:
    with SessionLocal.begin() as db:
        job = db.get(BackgroundJob, job_id)
        if job and job.status != JobStatus.CANCELLED.value:
            job.status, job.progress, job.result = JobStatus.SUCCEEDED.value, 100, result
            job.finished_at, job.lease_until = datetime.now(UTC), None
            increment("serviceops_jobs_succeeded_total", job_type=job.job_type)


def fail_job(job_id: str, error: str) -> None:
    with SessionLocal.begin() as db:
        job = db.get(BackgroundJob, job_id)
        if job:
            terminal = job.attempts >= job.max_attempts
            job.status = JobStatus.DEAD_LETTER.value if terminal else JobStatus.FAILED.value
            job.error, job.finished_at, job.lease_until = error[:2000], datetime.now(UTC), None
            increment("serviceops_jobs_failed_total", job_type=job.job_type)


def execute_job(job: BackgroundJob) -> dict[str, Any]:
    from serviceops_api.job_handlers import HANDLERS

    handler = HANDLERS[job.job_type]
    return handler(job.payload, job.id)


def worker_loop(
    *, worker_id: str | None = None, once: bool = False, idle_sleep: float = 1.0
) -> None:
    worker = worker_id or f"{socket.gethostname()}-{os.getpid()}"
    while True:
        job = claim_job(worker)
        if job:
            try:
                result = execute_job(job)
                complete_job(job.id, result)
            except Exception as exc:  # noqa: BLE001 - persisted as a safe failure reason
                fail_job(job.id, f"{type(exc).__name__}: {exc}")
        elif once:
            return
        else:
            client = _redis()
            if client:
                try:
                    client.blpop(
                        [f"serviceops:jobs:{priority}" for priority in (100, 75, 50, 25, 0)],
                        timeout=1,
                    )
                except Exception:  # noqa: BLE001 - retry queue polling without losing the worker
                    sleep(idle_sleep)
            else:
                sleep(idle_sleep)

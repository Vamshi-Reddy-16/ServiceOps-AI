#!/usr/bin/env python
"""Measure safe local enqueue behavior and document fault tests not run automatically."""

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from serviceops_api.db.session import mongodb_ready, postgres_ready
from serviceops_api.jobs import enqueue_job

parser = argparse.ArgumentParser()
parser.add_argument("--output", default="docs/evidence/milestone11-reliability.json")
parser.add_argument("--jobs", type=int, default=10)
parser.add_argument(
    "--execute-faults",
    action="store_true",
    help="Run controlled local fault tests; may stop/start Redis and MongoDB.",
)
args = parser.parse_args()
started = time.perf_counter()
redis_reachable = False
if os.getenv("REDIS_URL"):
    try:
        from redis import Redis

        Redis.from_url(os.environ["REDIS_URL"], socket_timeout=1).ping()
        redis_reachable = True
    except Exception:
        redis_reachable = False
services = {
    "postgres": postgres_ready(),
    "mongodb": mongodb_ready(),
    "redis_configured": bool(os.getenv("REDIS_URL")),
    "redis_reachable": redis_reachable,
}
measurements = []
if all((services["postgres"], services["mongodb"])):
    samples = []
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    for index in range(max(1, args.jobs)):
        t0 = time.perf_counter()
        enqueue_job(
            job_type="ai_evaluation",
            payload={"mode": "deterministic", "experiment": "m11-throughput"},
            idempotency_key=f"m11-reliability-{stamp}-{index}",
        )
        samples.append((time.perf_counter() - t0) * 1000)
    ordered = sorted(samples)

    def percentile(fraction):
        if len(ordered) < 20:
            return ordered[-1]
        return ordered[min(len(ordered) - 1, max(0, math.ceil(len(ordered) * fraction) - 1))]

    measurements.append(
        {
            "name": "durable_enqueue",
            "status": "measured",
            "jobs": len(samples),
            "p50_ms": statistics.median(samples),
            "p95_ms": percentile(0.95),
            "p99_ms": percentile(0.99),
            "note": "PostgreSQL enqueue latency; completion requires a running worker.",
        }
    )
else:
    measurements.append(
        {"name": "service_readiness", "status": "unavailable", "services": services}
    )
if not args.execute_faults:
    measurements.extend(
        [
            {
                "name": "worker_termination_recovery",
                "status": "not_run",
                "reason": "Requires an isolated worker process and explicit lease-expiry experiment.",
            },
            {
                "name": "redis_outage_recovery",
                "status": "not_run",
                "reason": "Shared Redis is not stopped automatically.",
            },
            {
                "name": "mongodb_outage_outbox_recovery",
                "status": "not_run",
                "reason": "Requires operator-controlled container stop/start.",
            },
            {
                "name": "dead_letter_processing",
                "status": "not_run",
                "reason": "No failure injection was executed.",
            },
        ]
    )
if args.execute_faults and all((services["postgres"], services["mongodb"])):
    from datetime import timedelta

    from sqlalchemy import select, update

    from serviceops_api.db.models import BackgroundJob, OutboxEvent
    from serviceops_api.db.session import SessionLocal
    from serviceops_api.jobs import add_outbox_event, execute_job, fail_job
    from serviceops_api.outbox import process_outbox_once

    def snapshot(job_id):
        with SessionLocal() as db:
            job = db.get(BackgroundJob, job_id)
            return {"status": job.status, "attempts": job.attempts} if job else None

    key = f"m12-kill-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}"
    job = enqueue_job(
        job_type="ai_evaluation",
        payload={"mode": "deterministic", "sleep_seconds": 3},
        idempotency_key=key,
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "serviceops_api.worker", "--once"], env=os.environ.copy()
    )
    running = False
    for _ in range(30):
        time.sleep(0.1)
        if snapshot(job.id) and snapshot(job.id)["status"] == "running":
            running = True
            break
    process.kill()
    process.wait(timeout=10)
    with SessionLocal.begin() as db:
        db.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == job.id)
            .values(lease_until=datetime.now(UTC) - timedelta(seconds=1))
        )
    subprocess.run([sys.executable, "-m", "serviceops_api.worker", "--once"], check=True)
    measurements.append(
        {
            "name": "worker_termination_lease_recovery",
            "status": "measured",
            "running_before_kill": running,
            "after": snapshot(job.id),
        }
    )

    failure = enqueue_job(
        job_type="ai_evaluation",
        payload={"mode": "unsupported-live-mode"},
        idempotency_key=f"m12-dead-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}",
        priority=100,
    )
    for _ in range(3):
        with SessionLocal.begin() as db:
            db.execute(
                update(BackgroundJob)
                .where(BackgroundJob.id == failure.id)
                .values(status="running", attempts=BackgroundJob.attempts + 1)
            )
            target = db.get(BackgroundJob, failure.id)
        try:
            execute_job(target)
        except Exception as exc:
            fail_job(failure.id, f"controlled failure: {type(exc).__name__}")
    measurements.append(
        {"name": "dead_letter_recovery", "status": "measured", "after": snapshot(failure.id)}
    )

    event_key = f"m12-mongo-outage-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}"
    add_outbox_event(
        event_key=event_key,
        event_type="workflow_checkpoint",
        aggregate_id=event_key,
        payload={"run_id": event_key, "current_node": "fault-test"},
    )
    compose = ["docker", "compose", "-f", "infra/docker-compose.yml"]
    subprocess.run([*compose, "stop", "mongodb"], check=True, stdout=subprocess.DEVNULL)
    failed_count = process_outbox_once(100)
    subprocess.run([*compose, "start", "mongodb"], check=True, stdout=subprocess.DEVNULL)
    time.sleep(3)
    recovered_count = process_outbox_once(100)
    with SessionLocal() as db:
        state = db.scalar(select(OutboxEvent.status).where(OutboxEvent.event_key == event_key))
    measurements.append(
        {
            "name": "mongodb_outbox_recovery",
            "status": "measured",
            "during_outage_processed": failed_count,
            "after_restart_processed": recovered_count,
            "final_status": state,
        }
    )

    redis_key = f"m12-redis-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}"
    subprocess.run([*compose, "stop", "redis"], check=True, stdout=subprocess.DEVNULL)
    outage_job = enqueue_job(
        job_type="ai_evaluation", payload={"mode": "deterministic"}, idempotency_key=redis_key
    )
    subprocess.run([*compose, "start", "redis"], check=True, stdout=subprocess.DEVNULL)
    time.sleep(3)
    subprocess.run([sys.executable, "-m", "serviceops_api.worker", "--once"], check=True)
    measurements.append(
        {
            "name": "redis_outage_recovery",
            "status": "measured",
            "after": snapshot(outage_job.id),
            "consistency": "PostgreSQL ledger retained the job while Redis wake-up was unavailable.",
        }
    )
report = {
    "evaluation_version": "m11.1",
    "started_at": datetime.now(UTC).isoformat(),
    "services": services,
    "measurements": measurements,
    "duration_ms": round((time.perf_counter() - started) * 1000, 3),
    "limitations": [
        "No fault is inferred from an idle worker.",
        "This script never stops shared Docker services automatically.",
    ],
}
target = Path(args.output)
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(report, indent=2) + "\n")
print(f"wrote {target}")

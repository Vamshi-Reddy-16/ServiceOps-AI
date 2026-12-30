#!/usr/bin/env python
"""Measure safe local enqueue behavior and document fault tests not run automatically."""

import argparse
import json
import os
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

from serviceops_api.db.session import mongodb_ready, postgres_ready
from serviceops_api.jobs import enqueue_job

parser = argparse.ArgumentParser()
parser.add_argument("--output", default="docs/evidence/milestone11-reliability.json")
parser.add_argument("--jobs", type=int, default=10)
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
    measurements.append(
        {
            "name": "durable_enqueue",
            "status": "measured",
            "jobs": len(samples),
            "p50_ms": statistics.median(samples),
            "p95_ms": ordered[max(0, int(len(samples) * 0.95) - 1)],
            "p99_ms": ordered[max(0, int(len(samples) * 0.99) - 1)],
            "note": "PostgreSQL enqueue latency; completion requires a running worker.",
        }
    )
else:
    measurements.append(
        {"name": "service_readiness", "status": "unavailable", "services": services}
    )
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

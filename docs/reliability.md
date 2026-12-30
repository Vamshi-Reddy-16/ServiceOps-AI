# Milestone 10 — durable execution runbook

FastAPI writes a `background_jobs` row in PostgreSQL and then pushes its ID to a Redis priority list. Redis is a wake-up transport, not the source of truth. A worker claims queued or lease-expired rows using `SELECT ... FOR UPDATE SKIP LOCKED`, renews a bounded lease, updates progress and persists terminal state. A worker restart therefore leaves queued jobs recoverable. Duplicate enqueue requests are collapsed by the unique `idempotency_key` constraint.

```bash
docker compose -f infra/docker-compose.yml up -d postgres mongodb redis
alembic upgrade head
REDIS_URL=redis://localhost:6379/0 python -m serviceops_api.worker
```

The optional Compose worker is available with `docker compose -f infra/docker-compose.yml --profile workers up --build`.

Supported job types are `optimization`, `document_index`, `transcription`, `ai_evaluation` and `full_day_simulation`. API endpoints are `POST /api/v1/jobs`, `GET /api/v1/jobs`, `GET /api/v1/jobs/{id}`, `GET /api/v1/jobs/{id}/events` (SSE), `POST /api/v1/jobs/{id}/cancel`, `POST /api/v1/jobs/{id}/retry`, `GET /api/v1/jobs/metrics` and `GET /api/v1/jobs/checkpoints/{run_id}`.

Cancellation, retry and job creation are administrator/operations-manager mutations when security enforcement is enabled. Redis transport is at-least-once; the system does not claim exactly-once delivery. Business effects retain PostgreSQL uniqueness constraints and idempotency checks.

Each persisted LangGraph state writes a versioned PostgreSQL `workflow_checkpoints` row. `outbox_events` records retryable workflow checkpoint synchronization and the outbox worker writes it to MongoDB. Mongo failures leave the event pending; after ten failures it becomes `dead_letter` for manual review. This is not a claim that MongoDB and PostgreSQL commit atomically.

Gemini calls use bounded retries, exponential backoff, an execution budget and a process-local circuit breaker. Provider failures remain visible and deterministic fallback is never labelled as successful Gemini execution.

Local verification measured one real Redis-backed enqueue/worker execution, duplicate collapse, PostgreSQL checkpoint persistence and MongoDB outbox synchronization. No throughput, recovery-time or failure-rate number is claimed because controlled worker-kill and outage benchmarks were not run. Prometheus-compatible counters are exposed at `/metrics` and contain no customer text or credentials.

# ServiceOps-AI

AI-powered appliance repair appointment confirmation and technician scheduling system for the Shramii AI/ML internship assignment.

## Milestone 2

Milestone 2 extends the database foundation with a small, explainable agent workflow:

- `backend/`: FastAPI service with a versioned health endpoint and pytest coverage.
- `frontend/`: React + TypeScript + Vite shell styled with Tailwind CSS.
- `infra/`: Docker Compose definitions for PostgreSQL and MongoDB.
- `docs/`: architecture, requirements mapping, database evidence and milestone tracking.
- `backend/alembic/`: versioned SQLAlchemy schema migration.

This milestone implements a compiled LangGraph workflow with calling, detail, decision and human-handoff nodes; deterministic bilingual extraction; transactional cancellation/rescheduling/waiting-list promotion; durable do-not-call preferences; and a persistent simulation API. Gemini, production RAG and LangSmith tracing remain explicitly deferred.

## Local development

Prerequisites: Conda, Python 3.12, Node.js 20+, npm, and Docker Desktop.

```bash
cp .env.example .env
conda create -n serviceops-ai python=3.12 -y
conda activate serviceops-ai
python -m pip install -e '.[dev,ai]'
docker compose -f infra/docker-compose.yml up -d
alembic upgrade head
python -m serviceops_api.seed
uvicorn serviceops_api.main:app --reload --app-dir backend
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Run checks from the repository root:

```bash
make test
make lint
make frontend-build
```

Start local persistence services when Docker is available:

```bash
docker compose -f infra/docker-compose.yml up -d
```

If Docker is not on `PATH` on macOS, run:

```bash
export PATH="$HOME/.docker/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"
```

## Database and API commands

The target date defaults to tomorrow in `Asia/Kolkata`; set `TARGET_SERVICE_DATE=YYYY-MM-DD` or pass `--service-date` to the seed command for deterministic runs. Re-running the seed is idempotent and uses stable synthetic IDs.

```bash
alembic upgrade head
python -m serviceops_api.seed --service-date 2026-12-30
make integration-test
```

API endpoints include `/api/v1/readiness`, `/api/v1/customers`, `/api/v1/technicians`, `/api/v1/visits`, `/api/v1/slots`, `/api/v1/waiting-list`, `/api/v1/schedule`, and visit allocation/cancellation/call-response routes. See `docs/database-schema.md` for the relationship diagram and executable PostgreSQL/MongoDB queries.

Milestone 2 simulation endpoints include `POST /api/v1/interactions`, `POST /api/v1/interactions/{run_id}/responses`, `GET /api/v1/interactions/{run_id}`, `GET /api/v1/interactions/{run_id}/history`, `GET /api/v1/decision-logs`, `GET /api/v1/human-escalations`, and `POST /api/v1/simulations/full-day`.

PostgreSQL is used for customers, technicians, canonical time slots, visits, call-response history and final allocations because these records require foreign keys, constraints and transactions. MongoDB is used for transcripts, extracted details, decision logs and human escalation records because these documents are append-oriented, schema-versioned conversation artifacts. PostgreSQL remains the authoritative scheduling source.

## Verification and limitations

```bash
make test
make lint
make format-check
make frontend-lint
make frontend-test
make frontend-build
```

Milestone 2 tests use the actual Compose PostgreSQL and MongoDB services; they are not mock-only tests. Seeded rows and scripted interactions are synthetic fixtures, not genuine AI agent execution. The detail adapter is deterministic and no LLM call is made. LangSmith tracing, Gemini extraction and production RAG are intentionally deferred. Mongo write failures raise explicit errors; an outbox/retry worker is deferred.

Run all eight assignment fixtures against a date-scoped dataset:

```bash
python -m serviceops_api.seed --service-date 2027-01-01
curl -X POST 'http://localhost:8000/api/v1/simulations/full-day?service_date=2027-01-01'
```


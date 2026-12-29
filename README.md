# ServiceOps-AI

AI-powered appliance repair appointment confirmation and technician scheduling system for the Shramii AI/ML internship assignment.

## Milestone 1

Milestone 1 adds database foundations to the small, explainable monorepo:

- `backend/`: FastAPI service with a versioned health endpoint and pytest coverage.
- `frontend/`: React + TypeScript + Vite shell styled with Tailwind CSS.
- `infra/`: Docker Compose definitions for PostgreSQL and MongoDB.
- `docs/`: architecture, requirements mapping, database evidence and milestone tracking.
- `backend/alembic/`: versioned SQLAlchemy schema migration.

This milestone implements PostgreSQL scheduling foundations, MongoDB transcript/decision repositories, deterministic synthetic seed data, and REST endpoints. LangGraph, Gemini, RAG and the calling workflow remain out of scope.

## Local development

Prerequisites: Conda, Python 3.12, Node.js 20+, npm, and Docker Desktop.

```bash
cp .env.example .env
conda create -n serviceops-ai python=3.12 -y
conda activate serviceops-ai
python -m pip install -e '.[dev]'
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

Milestone 1 database tests use the actual Compose PostgreSQL and MongoDB services; they are not mock-only tests. Seeded rows are synthetic fixtures, not genuine AI agent execution. Mongo persistence failure handling is explicit, but an outbox/retry worker is deferred. Calling agents, LangGraph, Gemini, RAG and LangSmith are intentionally deferred to later milestones.


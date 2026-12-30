# ServiceOps-AI

AI-powered appliance repair appointment confirmation and technician scheduling system for the Shramii AI/ML internship assignment.

## Milestone 7 status

The repository is a modular monolith with:

- `backend/`: FastAPI service with a versioned health endpoint and pytest coverage.
- `frontend/`: React + TypeScript + Vite + Tailwind operations dashboard connected to FastAPI.
- `infra/`: Docker Compose definitions for PostgreSQL and MongoDB.
- `docs/`: architecture, requirements mapping, database evidence and milestone tracking.
- `backend/alembic/`: versioned SQLAlchemy schema migration.

Milestone 3 adds multi-turn detail collection, optional Gemini structured extraction, a deterministic multilingual adapter, a version-controlled synthetic knowledge base, local LangChain-compatible retrieval and grounded answers. Deterministic mode remains the default for reproducible tests; bounded live Gemini and LangSmith verification has been completed with authorized local credentials.

Live verification is now recorded in [docs/live-verification.md](docs/live-verification.md): Gemini `gemini-3.5-flash-lite`, multilingual extraction, grounded RAG, and genuine success/failure LangSmith traces were verified with bounded synthetic calls.

Milestone 4 adds the responsive command center at `http://localhost:5173`: live schedule board, visit roster, waiting list, decisions, escalations, persisted conversation evidence, interactive text simulation and full-day simulation controls. Milestone 5 completes final verification and submission-readiness evidence. Milestone 6 adds the production-security identity extension while preserving the original assignment workflow.

## Local development

Prerequisites: Conda, Python 3.12, Node.js 20+, npm, and Docker Desktop.

```bash
cp .env.example .env  # keep this file untracked; fill keys only when authorized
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

For local Chromium E2E verification:

```bash
cd frontend
npm install
npx playwright test --config=playwright.config.mjs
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
python scripts/validate_training_dataset.py
```

`AI_MODE=deterministic` makes no model call. To opt into a bounded live provider run, set `AI_MODE=gemini`, `GOOGLE_API_KEY`, and an approved `GEMINI_MODEL` in the untracked `.env`. LangSmith uses `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, and project `serviceops-ai`; credentials are never returned by the API or stored in workflow state.

API endpoints include `/api/v1/readiness`, `/api/v1/customers`, `/api/v1/technicians`, `/api/v1/visits`, `/api/v1/slots`, `/api/v1/waiting-list`, `/api/v1/schedule`, and visit allocation/cancellation/call-response routes. See `docs/database-schema.md` for the relationship diagram and executable PostgreSQL/MongoDB queries.

Simulation endpoints include `POST /api/v1/interactions`, `POST /api/v1/interactions/{run_id}/responses`, `GET /api/v1/interactions/{run_id}`, `GET /api/v1/interactions/{run_id}/history`, `GET /api/v1/decision-logs`, `GET /api/v1/human-escalations`, and `POST /api/v1/simulations/full-day`. The graph includes calling, detail, decision, local RAG and human-handoff nodes.

Milestone 6 secure identity mode is enabled with `SECURITY_ENFORCED=true` for
the backend and `VITE_SECURITY_ENFORCED=true` for the frontend. It provides
Argon2id password hashing, HttpOnly session cookies, CSRF protection, expiry,
revocation, RBAC roles, audit events, trusted hosts, request limits, login rate
limiting, security headers and correlation IDs. The first registered user is an
administrator; later registrations begin as read-only analysts. The default
development setting remains off so the original deterministic dashboard can be
reviewed without an account; it is not a production deployment configuration.
For distributed login throttling, start the optional Redis profile with
`docker compose -f infra/docker-compose.yml --profile security up -d redis` and
set `REDIS_URL=redis://localhost:6379/0`.

Milestone 6B adds the pinned [requirements.lock](requirements.lock), fresh
Python 3.12 audit verification, Bandit, pip-audit, npm audit, gitleaks and SBOM
checks in GitHub Actions. See [docs/dependencies.md](docs/dependencies.md) and
[docs/security.md](docs/security.md) for the advisory inventory, threat model
and explicit remaining limits.

Milestone 7 adds an additive knowledge-ingestion and retrieval subsystem. The
dashboard's Knowledge intelligence panel calls `/api/v1/knowledge/documents`,
`/api/v1/knowledge/search` and `/api/v1/knowledge/benchmark`. PDF, TXT,
Markdown, CSV and JSON uploads are SHA-256 deduplicated, versioned, chunked and
stored in PostgreSQL. The default retrieval path is deterministic BM25 plus
hashed-vector RRF so offline tests remain reproducible. Optional
`RETRIEVAL_MODE=sentence_transformer` uses the openly available multilingual
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` model; optional
cross-encoder reranking is disabled by default. The benchmark is a synthetic
domain fixture, not a claim about production customer performance.

Generate the exact 200-record evaluation fixture and report with:

```bash
PYTHONPATH=backend python scripts/generate_retrieval_dataset.py
PYTHONPATH=backend python scripts/evaluate_retrieval.py
HF_HUB_DISABLE_XET=1 PYTHONPATH=backend python scripts/evaluate_real_retrieval.py
```

The second command requires `requirements-retrieval.lock` and downloads the
MIT-licensed E5-small and Apache-2.0 multilingual mMARCO weights. It fails if
weights cannot load; it does not fall back to the hash proxy.

Milestone 7C uses the family-disjoint 304-query fixture and 24-document corpus:

```bash
HF_HUB_DISABLE_XET=1 python scripts/generate_retrieval_7c_fixture.py
HF_HUB_DISABLE_XET=1 python scripts/evaluate_retrieval_7c.py
```

See [docs/retrieval-7c-evaluation.md](docs/retrieval-7c-evaluation.md) and
[docs/evidence/retrieval-benchmark-7c.json](docs/evidence/retrieval-benchmark-7c.json).

Milestone 8 voice setup and limitations are documented in
[docs/voice-intelligence.md](docs/voice-intelligence.md). The default is an
explicit deterministic text fallback. Set `VOICE_STT_MODE=local_whisper` only
after installing the optional `voice` extra and verifying local model weights;
the API returns an error rather than claiming inference when unavailable.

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

Milestone 5 tests use the actual Compose PostgreSQL and MongoDB services for workflow integration; they are not mock-only database tests. Seeded rows and scripted interactions are synthetic fixtures, not genuine AI execution. The dashboard reports each run's deterministic or Gemini mode and never invents metrics. Mongo write failures raise explicit errors; an outbox/retry worker is deferred. Local Chromium screenshots and E2E results are recorded in [docs/submission-readiness.md](docs/submission-readiness.md).

Milestone 8 voice setup and limitations are documented in
[docs/voice-intelligence.md](docs/voice-intelligence.md). Run the bounded local
model smoke with `PYTHONPATH=backend python scripts/evaluate_voice_local.py`;
its artifact records actual model execution without fabricating WER/CER for
silent audio.

Milestone 8B uses the CC-BY-4.0 FLEURS validation split for bounded human-speech
evaluation. Run `PYTHONPATH=backend python scripts/benchmark_voice_fleurs.py`
after caching the three validation parquet files under the ignored
`data/voice_cache/fleurs/` directory. The benchmark keeps FLEURS results
separate from synthetic or appliance-domain claims.

Run all eight assignment fixtures against a date-scoped dataset:

```bash
python -m serviceops_api.seed --service-date 2027-01-01
curl -X POST 'http://localhost:8000/api/v1/simulations/full-day?service_date=2027-01-01'
```

Milestone 9 adds [Scheduling Intelligence](docs/scheduling-intelligence.md):
OR-Tools CP-SAT proposals, a deterministic greedy fallback, transactional human
approval, synthetic predictive baselines and a 1,000-scenario benchmark. Proposal
generation never changes PostgreSQL allocations; only an authorized approval
request can apply a plan. Predictive metrics are synthetic experiments, not real
customer or appliance-service performance claims.

Milestone 10 adds [durable distributed execution](docs/reliability.md):
PostgreSQL-backed jobs, Redis priority wake-up queues, worker leases, idempotency,
LangGraph checkpoints, a retryable MongoDB outbox, Gemini circuit breaking,
Prometheus-compatible metrics and the Agent Operations Center. Redis is treated as
at-least-once transport; PostgreSQL constraints and idempotency protect business
effects. Reliability benchmark numbers are not claimed unless measured.

### Milestone 11 evaluation

Run the offline deterministic quality gate and inspect its JSON/CSV evidence:

```bash
PYTHONPATH=backend conda run -n serviceops-ai python scripts/run_evaluations.py
PYTHONPATH=backend conda run -n serviceops-ai python scripts/check_evaluation_gate.py
```

The dashboard's Evaluation Studio reads the same artifacts. Provider-dependent
Gemini/LangSmith checks and distributed fault-injection measurements remain
explicitly opt-in and are never represented as zero or as passed when unavailable.
See [docs/evaluation.md](docs/evaluation.md).

### Milestone 12 Operations Studio and reporting

The dashboard now provides a responsive Operations Studio shell with workspace
navigation, command palette (`Ctrl/Cmd+K`), dark/light theme toggle and report
downloads. Reports are generated from PostgreSQL/job/evaluation evidence, redact
customer PII and are available as JSON, CSV or PDF through `/api/v1/reports`.

### Milestone 13 containerized deployment

Run the complete local stack with Docker Compose:

```bash
export PATH="$HOME/.docker/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker compose -f infra/docker-compose.yml up -d --build
curl http://localhost:8080/api/v1/readiness
```

This starts the migration job, FastAPI, worker, React/Nginx, PostgreSQL,
MongoDB, Redis, Prometheus and Grafana. See
[docs/deployment.md](docs/deployment.md) for health checks, backups, restore
verification and observability. This is local deployment readiness evidence,
not a claim of production or cloud deployment.

The controlled local reliability evidence is written to
`docs/evidence/milestone11-reliability.json`. It includes worker termination and
lease recovery, Redis wake-up outage recovery, MongoDB outbox recovery and
dead-letter processing. Live Gemini and LangSmith remain unavailable unless the
current shell has authorized credentials and quota; the implementation does not
turn that absence into a fabricated result.

### Milestone 14 release audit

The backend and frontend runtime images use pinned Alpine digests and separate
runtime dependencies. Final local Trivy scans report zero HIGH/CRITICAL
findings for both application images. See
[docs/security-remediation-m14.md](docs/security-remediation-m14.md) and the
machine-readable reports under `docs/evidence/`. The `v1.0.0-rc.1` tag is only
created after the final hosted security workflow passes.

### Milestone 15 — premium dashboard and optional telephony

The Operations Studio now uses the local InsureTwin Sprint visual reference for
its light editorial workspace, with responsive navigation, refined cards,
consistent spacing and a retained dark theme. Existing scheduling,
conversation, voice, RAG, jobs, evaluation and security modules remain backed
by FastAPI APIs. Optional Twilio setup and deterministic no-call behavior are
documented in [docs/milestone15.md](docs/milestone15.md). Twilio credentials
remain server-side; never commit `.env`.

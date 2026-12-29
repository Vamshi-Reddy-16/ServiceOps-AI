# ServiceOps-AI

AI-powered appliance repair appointment confirmation and technician scheduling system for the Shramii AI/ML internship assignment.

## Milestone 0

Milestone 0 establishes a small, explainable monorepo foundation:

- `backend/`: FastAPI service with a versioned health endpoint and pytest coverage.
- `frontend/`: React + TypeScript + Vite shell styled with Tailwind CSS.
- `infra/`: Docker Compose definitions for PostgreSQL and MongoDB.
- `docs/`: architecture, requirements mapping and milestone tracking.

No customer calling flow, agent orchestration, database persistence, RAG, or model integration is implemented yet. Those belong to later milestones.

## Local development

Prerequisites: Python 3.12, Node.js 20+, npm, and Docker Desktop.

```bash
cp .env.example .env
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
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


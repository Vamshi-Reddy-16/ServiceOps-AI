# Milestone 13 local deployment

This is a reproducible local container deployment, not a production deployment.
It uses Docker Compose for PostgreSQL, MongoDB, Redis, a migration job, FastAPI,
the worker, React/Nginx, Prometheus and Grafana. No cloud resources or paid
services are provisioned.

```bash
export PATH="$HOME/.docker/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker compose -f infra/docker-compose.yml up -d --build
curl http://localhost:8080/api/v1/readiness
```

The migration service must exit successfully before the API and worker start.
Nginx serves the frontend and proxies `/api/`, SSE and WebSocket-compatible HTTP
upgrades to FastAPI. Persistent named volumes are used for database, Redis AOF,
Prometheus and Grafana data. Backend and frontend application images run as the
non-root `serviceops` user; credentials are supplied only through environment
variables and are never copied into images.

The backend runtime is pinned to a Python 3.12 Alpine digest and the frontend
runtime is pinned to an Nginx 1.29 Alpine digest. Both runtime images upgrade
their base package set during the build. The runtime dependency lock excludes
test and lint tools; see `docs/security-remediation-m14.md` for exact digests
and Trivy evidence.

Endpoints:

- Dashboard: `http://localhost:8080`
- API health: `http://localhost:8080/api/v1/health`
- API readiness: `http://localhost:8080/api/v1/readiness`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000` (local demo credentials only)

ARM64 is supported by the Python/Node base images and the existing Apple Silicon
Docker engine. The Compose file is also portable to Linux hosts with the same
Docker interfaces. The repository does not claim a cloud deployment.

## Backup and restore

```bash
bash infra/backup/backup_local.sh backups/manual-$(date -u +%Y%m%dT%H%M%SZ)
bash infra/backup/restore_local.sh backups/manual-<timestamp>
```

The scripts use `pg_dump`/`pg_restore` and `mongodump`/`mongorestore` inside the
running disposable services. Redis uses append-only persistence in its named
volume; it is a wake-up transport, while PostgreSQL remains the job-state source
of truth. Restore verification must compare appointment, user, checkpoint,
outbox and Mongo collection counts before and after restore.

## Observability

Prometheus scrapes the redacted `/metrics` endpoint. Grafana is provisioned with
HTTP request, worker job and queue activity panels. The application emits request
correlation IDs and does not put credentials or customer transcript content in
metrics labels. Resource snapshots are local measurements only and are recorded
with the milestone evidence.

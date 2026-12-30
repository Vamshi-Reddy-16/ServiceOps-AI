#!/usr/bin/env bash
set -euo pipefail
out_dir="${1:-backups/$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$out_dir"
docker compose -f infra/docker-compose.yml exec -T postgres pg_dump -U "${POSTGRES_USER:-serviceops}" -d "${POSTGRES_DB:-serviceops}" --format=custom > "$out_dir/postgres.dump"
docker compose -f infra/docker-compose.yml exec -T mongodb mongodump --db "${MONGODB_DATABASE:-serviceops}" --archive --gzip > "$out_dir/mongodb.archive.gz"
printf 'backup written to %s\n' "$out_dir"

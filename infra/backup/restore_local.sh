#!/usr/bin/env bash
set -euo pipefail
backup_dir="${1:?backup directory required}"
test -f "$backup_dir/postgres.dump" && test -f "$backup_dir/mongodb.archive.gz"
docker compose -f infra/docker-compose.yml exec -T postgres pg_restore -U "${POSTGRES_USER:-serviceops}" -d "${POSTGRES_DB:-serviceops}" --clean --if-exists < "$backup_dir/postgres.dump"
docker compose -f infra/docker-compose.yml exec -T mongodb mongorestore --db "${MONGODB_DATABASE:-serviceops}" --archive --gzip --drop < "$backup_dir/mongodb.archive.gz"
printf 'restored from %s\n' "$backup_dir"

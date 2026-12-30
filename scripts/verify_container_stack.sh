#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.docker/bin:/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker compose -f infra/docker-compose.yml up -d --build
for service in postgres mongodb redis migrate backend worker frontend nginx prometheus grafana; do
  docker compose -f infra/docker-compose.yml ps "$service"
done
curl --fail --silent http://localhost:8080/api/v1/health >/dev/null
curl --fail --silent http://localhost:8080/api/v1/readiness >/dev/null
printf 'container stack readiness passed\n'
